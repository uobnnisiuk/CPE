"""E2 front door, proof interlock and exact local dispatch."""
import csv
import io
from pathlib import Path
import subprocess
import time
import zipfile

from ..line import cpu, decide, invest
from ..plant import (HERE, Guard, Halt, Ledger, Pins, audit, decode, digest, encode,
                     read, require, save_new, version)
from . import engine
from .intake import resolve, unpack


class SourcePins(Pins):
    def __init__(self, attachment):
        self.paths = {"attachment": attachment, "model": HERE / "training.json",
                      "inspector": engine.INSPECTOR}
        for core in ("plant", "line", "equipment", "quality"):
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
    try:
        result = xri.perform("QA", "verify", "qa", payload)
    except (subprocess.SubprocessError, OSError, ValueError):
        result = dict(verdict="Inconclusive", errors=["inspector unavailable"], checked=[])
    valid = passed(result, artifacts) and version(payload) == before
    db.send("observation", "QA", "L2", "Inspected", pass_all=valid, target=target)
    proof = dict(g1=db.objects["g1"], g3=db.objects["g3"], target=target,
                 package=digest(candidate), inspector=xri.guard.pins.hashes["inspector"],
                 method="source-recomputation-v1", result=result, input=before)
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
                and passed(proof["result"], artifacts), "release refused")
        unpack_product(candidate, artifacts)
        permit = db.put("Release", "permit", dict(gate=version(gate), package=digest(candidate)))
        db.send("governance", "Release", "Dispatch", "Permitted", permit=permit)
    with guard.commit("Dispatch", "provide"):
        save_new(db.path / "delivery.zip", candidate)
        db.send("data", "Dispatch", "Owner", "Delivered", package=digest(candidate))


def submit(plant, name, request, attachment, policy="auto"):
    with plant.lock("worker", False):
        start, cpu0 = time.monotonic_ns(), cpu()
        db = Ledger(plant, name)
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
            xri = engine.OrderXRI(guard, decode(pins.raw["model"]))
            objective = invest(db, xri, None)
            files = unpack(pins.raw["attachment"], attachment.name)
            phase = "planning"
            contract, steps, topo = engine.plan(db, xri, request, files, objective)
            phase = "production"
            products = engine.supervise(db, xri, files, contract, steps, topo, stats, states)
            phase = "inspection"
            candidate = inspect(db, xri, request, files, contract, products)
            states["qa"] = "Accepted"
            phase = "release"
            release(db, guard, candidate)
            status, phase = "Delivered", "complete"
        except (Halt, OSError, ValueError, RecursionError, csv.Error, zipfile.BadZipFile) as exc:
            reason = str(exc) if isinstance(exc, Halt) else type(exc).__name__
            status = exc.status if isinstance(exc, Halt) else "Blocked"
            for node in states:
                if states[node] == "Running":
                    states[node] = status
            stats["defects"] = int(phase == "inspection")
            db.send("governance", "GOV", "L4", "interlock", phase=phase, reason=reason)
            db.send("control", "L2" if states else "L3", "L3" if states else "L4",
                    "escalate", reason=reason, status=status)
        db.put("L2", "instance", dict(id=name, g2=db.objects.get("g2"), nodes=states))
        stats.update(status=status, phase=phase, reason=reason, calls=guard.calls if guard else 0,
                     inferences=xri.inferences if xri else 0,
                     first_pass=status == "Delivered" and stats["recoveries"] == 0,
                     elapsed_ns=time.monotonic_ns()-start, cpu_ms=round((cpu()-cpu0)*1000, 3))
        ref = db.put("L3", "summary", stats)
        db.send("observation", "L3", "L4", "performance", summary=ref, **stats)
        db.send("observation", "L3", "IMP", "outcome", summary=ref, phase=phase, status=status)
        action = decide(stats)
        db.put("L4", "decision", dict(summary=ref, next=action, value=int(status == "Delivered")))
        db.send("control", "L4", "Owner", action)
        db.seal()
        return stats



def check_trace(path, instance, steps, lineage, products, payload, stats, proof):
    """Cross-check graph edges, observation order, equipment responses and release."""
    events = [decode(row) for row in read(path / "events.jsonl").splitlines()]
    for i, event in enumerate(events, 1):
        require(event["seq"] == i and event["run"] == instance["id"], "event identity")
    phases = ["Produced", "Inspected", "evidence", "gate", "ProductAccepted",
              "permit", "Permitted", "Delivered", "performance", "outcome", "decision"]
    require([e["event"] for e in events if e["event"] in phases] == phases, "event order")
    requests = [e for e in events if e["channel"] == "resource"]
    replies = [e for e in events if e["sender"] == "XRI"]
    require(len(requests) == len(replies) == stats["calls"], "equipment count")
    actual = {}
    for i, (q, a) in enumerate(zip(requests, replies), 1):
        d = a["details"]
        require(q["seq"] < a["seq"] and q["event"] == a["event"]
                and q["details"]["call"] == d["call"] == i and q["sender"] == a["to"],
                "equipment response")
        if "node" in d and d["state"] == "ok":
            require(d["node"] not in actual, "duplicate result")
            actual[d["node"]] = (a["event"], d["output"])
            if d["node"] == "qa":
                require(d["input"] == version([payload]) and a["to"] == "QA", "inspection input")
    require(actual.keys() == steps.keys() and actual["qa"] == ("verify", version(proof["result"])),
            "inspection trace")
    require(lineage.keys() == steps.keys()-{"qa"}, "missing lineage")
    for name, row in lineage.items():
        step = steps[name]
        require(row["operation"] == step["device"]
                and actual[name] == (step["device"], row["output"])
                and row["parents"] == {k: lineage[k]["output"] for k in step["deps"]},
                "lineage mismatch")
        if name in products:
            require(row["output"] == version(products[name]), "wrong result")
    require(decode(read(path / "decision.json")) ==
            dict(summary=version(stats), next=decide(stats), value=1), "L4 summary")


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
            and g2["g1"] == version(g1) and g2["steps"] == engine.graph(contract)
            and g3["g2"] == version(g2), "provenance")
    instance = get("instance")
    require(instance["g2"] == version(g2) and instance["nodes"] ==
            {n: "Accepted" for n in g2["steps"]}, "unaccepted node")
    hashes = g3["artifacts"]
    require(sorted(hashes) == contract["products"], "missing products")
    blob = read(path / "delivery.zip")
    products = unpack_product(blob, hashes)
    proof, gate = get("evidence"), get("gate")
    payload = dict(request=request, files=files, contract=contract, products=products)
    require(proof["input"] == version(payload) and proof["g1"] == version(g1)
            and proof["g3"] == version(g3) and proof["inspector"] == pins.hashes["inspector"]
            and proof["target"] == version(hashes) and proof["package"] == digest(blob)
            and gate == dict(evidence=version(proof), target=version(hashes), package=digest(blob))
            and get("permit") == dict(gate=version(gate), package=digest(blob)), "approval chain")
    check_trace(path, instance, g2["steps"], g3["lineage"], products, payload, get("summary"), proof)
    require(passed(proof["result"], hashes) and passed(engine.independent(payload), hashes),
            "independent replay")
    pins.check()
    require(manifest == audit(path), "changed during verification")
    return dict(status="Verified", run=instance["id"], artifacts=hashes, package=digest(blob))
