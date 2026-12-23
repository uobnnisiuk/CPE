"""E3 front door, proof interlock and exact local dispatch."""
from copy import copy
import csv
import io
from pathlib import Path
import subprocess
import time
import zipfile

from ..line import cpu, decide, invest
from ..plant import (ATTEMPTS, MAX_CALLS, SECONDS, HERE, Guard, Halt, Ledger, Pins, audit,
                     decode, digest, encode, folder, read, require, safe_id, save_new, sync_dir,
                     version)
from . import engine, planning
from .trace import check_trace
from .intake import resolve, unpack


class SourcePins(Pins):
    def __init__(self, attachment):
        self.paths = {"attachment": attachment, "model": HERE / "training.json",
                      "inspector": engine.INSPECTOR}
        for core in ("plant", "line", "equipment", "quality", "resources"):
            self.paths["core/" + core] = HERE / (core + ".py")
        root = Path(__file__).resolve().parent
        for module in sorted(root.rglob("*.py")):
            if module != engine.INSPECTOR:
                self.paths[module.relative_to(root).as_posix()] = module
        self.raw = {k: read(p) for k, p in self.paths.items()}
        self.hashes = {k: digest(v) for k, v in self.raw.items()}


def package(products):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in sorted(products.items()):
            archive.writestr(zipfile.ZipInfo(name), text.encode())
    return buffer.getvalue()


def unpack_product(blob, artifacts):
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        require(sorted(z.namelist()) == sorted(artifacts), "package contents")
        require(sum(e.file_size for e in z.infolist()) <= 500_000, "package size")
        actual = {k: z.read(k) for k in artifacts}
    require({k: digest(b) for k, b in actual.items()} == artifacts, "package bytes")
    return {k: v.decode() for k, v in actual.items()}


def passed(result, names):
    return (type(result) is dict and result.keys() == {"verdict", "errors", "checked"}
            and result["verdict"] == "Pass" and result["errors"] == []
            and type(result["checked"]) is list and all(type(k) is str for k in result["checked"])
            and sorted(result["checked"]) == sorted(names))


def inspect(db, xri, request, files, contract, products):
    artifacts = decode(read(db.path / "g3.json"))["artifacts"]
    target = version(artifacts)
    require(sorted(artifacts) == contract["products"], "missing product")
    candidate = package(products)
    payload = dict(request=request, contract=contract, files=files,
                   products=unpack_product(candidate, artifacts))
    before = version(payload)
    answers = {}
    for op in planning.METHODS:
        try:
            answers[op] = xri.perform("QA", op, "qa", payload)
        except (subprocess.SubprocessError, OSError, ValueError):
            answers[op] = dict(verdict="Inconclusive", errors=["inspector unavailable"], checked=[])
    valid = all(passed(r, artifacts) for r in answers.values()) and version(payload) == before
    db.send("observation", "QA", "L2", "Inspected", pass_all=valid, target=target)
    proof = dict(g1=db.objects["g1"], g3=db.objects["g3"], target=target,
                 package=digest(candidate), inspector=xri.guard.pins.hashes["inspector"],
                 methods=planning.METHODS, result=answers["verify"], input=before,
                 equipment_input=version([payload]), properties=answers["properties"],
                 predicates=xri.guard.pins.hashes["properties.py"])
    evidence = db.put("QA", "evidence", proof)
    require(read(db.path / "evidence.json") == encode(proof), "missing evidence")
    require(valid, "QA denied")
    gate = dict(evidence=evidence, target=target, package=digest(candidate))
    with xri.guard.commit("QA", "accept"):
        db.put("QA", "gate", gate)
        db.send("control", "QA", "L2", "ProductAccepted", **gate)
    return candidate


def release(db, guard, candidate):
    with guard.commit("Release", "authorize"):
        gate = decode(read(db.path / "gate.json"))
        proof = decode(read(db.path / "evidence.json"))
        artifacts = decode(read(db.path / "g3.json"))["artifacts"]
        require(gate == dict(target=version(artifacts), evidence=version(proof),
                             package=digest(candidate))
                and db.objects.get("gate") == version(gate)
                and proof["g1"] == db.objects["g1"] and proof["g3"] == db.objects["g3"]
                and proof["package"] == digest(candidate) and proof["target"] == version(artifacts)
                and proof["methods"] == planning.METHODS
                and proof["inspector"] == guard.pins.hashes["inspector"]
                and proof["predicates"] == guard.pins.hashes["properties.py"]
                and passed(proof["result"], artifacts)
                and passed(proof["properties"], artifacts), "release refused")
        unpack_product(candidate, artifacts)
        permit = db.put("Release", "permit", dict(gate=version(gate), package=digest(candidate)))
        db.send("governance", "Release", "Dispatch", "Permitted", permit=permit)
    with guard.commit("Dispatch", "provide"):
        save_new(db.path / "delivery.zip", candidate)
        db.send("data", "Dispatch", "Owner", "Delivered", package=digest(candidate))


def submit(plant, name, request, attachment, policy="auto", *, controls=engine.Controls()):
    with plant.lock("worker", False):
        start, cpu0 = time.monotonic_ns(), cpu()
        # Publish the entire sealed run by one directory rename. Incomplete
        # transactions stay private, reserve their ID and cannot be looked up.
        dest = plant.runs / safe_id(name)
        if dest.exists() or dest.is_symlink():
            raise FileExistsError(name)
        staging = copy(plant)
        staging.runs = folder(plant.root / ".pending")
        db = Ledger(staging, name)
        guard = xri = None
        states = {}
        status, reason, phase = "Blocked", "", "intake"
        stats = dict(attempts=0, recoveries=0, rework=0, defects=0)
        try:
            require(policy in ("auto", "自動", "自動（CPEに一任）"), "unsupported policy")
            pins = SourcePins(attachment)
            guard = Guard(db, pins)
            guard.check()
            db.send("data", "Owner", "L3", "intake", request=version(request),
                    attachment=pins.hashes["attachment"], policy=policy)
            xri = engine.OrderXRI(guard, engine.install(decode(pins.raw["model"]), controls.offline))
            objective = invest(db, xri, None)
            files = unpack(pins.raw["attachment"], attachment.name)
            phase = "planning"
            contract, steps, topo = engine.plan(db, xri, request, files, objective, controls.design)
            phase = "production"
            products = engine.supervise(db, xri, files, contract, steps, topo, stats, states,
                                        controls.choose_ready, controls.agent)
            phase = "inspection"
            candidate = inspect(db, xri, request, files, contract, products)
            states["qa"] = "Accepted"
            phase = "release"
            release(db, guard, candidate)
            status, phase = "Delivered", "complete"
        except (Halt, OSError, ValueError, TypeError, LookupError, RecursionError,
                subprocess.SubprocessError, csv.Error, zipfile.BadZipFile) as exc:
            reason = str(exc) if isinstance(exc, Halt) else type(exc).__name__
            status = exc.status if isinstance(exc, Halt) else "Blocked"
            for node in states:
                if states[node] == "Running":
                    states[node] = status
            stats["defects"] += int(phase == "inspection")
            db.send("governance", "GOV", "L4", "interlock", phase=phase, reason=reason)
            db.send("control", "L2" if states else "L3", "L3" if states else "L4",
                    "escalate", reason=reason, status=status)
        db.put("L2", "instance", dict(id=name, g2=db.objects.get("g2"), nodes=states))
        stats.update(status=status, phase=phase, reason=reason, calls=guard.calls if guard else 0,
                     inferences=xri.inferences if xri else 0,
                     first_pass=status == "Delivered" and stats["recoveries"] == stats["rework"] == 0,
                     elapsed_ns=time.monotonic_ns()-start, cpu_ms=round((cpu()-cpu0)*1000, 3))
        ref = db.put("L3", "summary", stats)
        db.send("observation", "L3", "L4", "performance", summary=ref, **stats)
        db.send("observation", "L3", "IMP", "outcome", summary=ref, phase=phase, status=status)
        action = decide(stats)
        db.put("L4", "decision", dict(summary=ref, next=action, value=int(status == "Delivered")))
        db.send("control", "L4", "Owner", action)
        db.seal()
        if status == "Delivered":
            sealed = audit(db.path)
            check_trace(db.path)
        with plant.lock("boundary"):
            if status == "Delivered":
                guard.check()
                db.verify()
                require(read(db.path / "delivery.zip") == candidate, "pending delivery")
                require(sealed == audit(db.path), "changed after sealing")
            else:
                require(not (db.path / "delivery.zip").exists(), "quarantined incomplete dispatch")
            db.path.rename(dest)
            sync_dir(plant.runs)
        return stats



def verify(path, attachment, request):
    """Read-only replay of contract binding, gates and the independent inspection."""
    manifest = audit(path)
    def get(name):
        return decode(read(path / (name + ".json")))
    require(get("summary")["status"] == "Delivered", "not delivered")
    g1, g2, g3 = get("g1"), get("g2"), get("g3")
    pins = SourcePins(attachment)
    require(g1["inputs"] == pins.hashes and g1["request"] == request, "wrong input")
    files = unpack(pins.raw["attachment"], attachment.name)
    contract = resolve(request, files)
    require(g1["contract"] == contract
            and g1["ac"] == engine.FAMILIES[contract["kind"]].acceptance(contract)
            and g1["parent"] == version(get("objective"))
            and g1["sources"] == {k: digest(v.encode()) for k, v in files.items()}
            and g2["g1"] == version(g1)
            and g3["g2"] == version(g2), "provenance")
    objective = dict(value="one correct local dispatch", calls=MAX_CALLS, seconds=SECONDS,
                     attempts=ATTEMPTS, workers=1, trials=1, previous=None)
    require(g1["policy"] == "auto" and version(get("objective")) == version(objective),
            "objective drift")
    offline = [row["id"] for row in g2["equipment"] if not row["available"]]
    bank = engine.install(decode(pins.raw["model"]), offline)
    def choices(actor, op):
        return bank.eligible(engine.need(op), actor, MAX_CALLS-2)
    method, selection = planning.select(contract, files, objective, 2, choices)
    require(g2["steps"] == engine.graph(contract, method), "unexpected design")
    topo = planning.validate(contract, g2["steps"], objective, 2, choices, method)
    expected = planning.definition(version(g1), g2["steps"], topo,
                                   g2["proposal"], bank.inventory(), selection)
    require(version(g2) == version(expected), "plan drift")
    instance = get("instance")
    require(instance["g2"] == version(g2) and instance["nodes"] ==
            {n: "Accepted" for n in g2["steps"]}, "unaccepted node")
    hashes = g3["artifacts"]
    require(sorted(hashes) == contract["products"], "missing products")
    blob = read(path / "delivery.zip")
    products = unpack_product(blob, hashes)
    proof, gate = get("evidence"), get("gate")
    payload = dict(request=request, files=files, contract=contract, products=products)
    require(proof["input"] == version(payload) and proof["equipment_input"] == version([payload])
            and proof["g1"] == version(g1)
            and proof["g3"] == version(g3) and proof["inspector"] == pins.hashes["inspector"]
            and proof["predicates"] == pins.hashes["properties.py"]
            and proof["methods"] == planning.METHODS and proof["target"] == version(hashes) and proof["package"] == digest(blob)
            and gate == dict(evidence=version(proof), target=version(hashes), package=digest(blob))
            and get("permit") == dict(gate=version(gate), package=digest(blob)), "approval chain")
    check_trace(path, bank)
    # Read-only replay of the selected pure devices to bind intermediate inputs.
    from .harness import arguments
    values = {}
    for node in topo[:-1]:
        step = g2["steps"][node]
        row = g3["lineage"][node]
        args = arguments(step, files, contract, values)
        require(row["input"] == version(args), "stage input")
        value = bank.items[row["device"]].run(*args)
        require(row["output"] == version(value)
                and (node not in products or products[node] == value), "stage output")
        values[node] = value
    require(passed(proof["result"], hashes) and passed(engine.independent(payload), hashes)
            and passed(proof["properties"], hashes) and passed(engine.predicates(payload), hashes),
            "independent replay")
    pins.check()
    require(manifest == audit(path), "changed during verification")
    return dict(status="Verified", run=instance["id"], artifacts=hashes, package=digest(blob))
