"""Generate a bounded software order. Never interpret model output in the controller."""
from copy import copy
from pathlib import Path
import time

from ..plant import (HERE, Guard, Halt, Ledger, Pins, audit, decode, digest, encode, folder,
                     read, require, safe_id, save_new, sync_dir, version)
from ..orders.runtime import package, unpack_product
from . import equipment, planning, plugins, relations, synthesis, workflow
from .equipment import LIMITS, Meter, passes


class Inputs(Pins):
    def __init__(self, attachment, assurance=None, stock=None, routing=None):
        self.paths = {"order": attachment}
        if assurance is not None:
            self.paths["assurance"] = assurance
        if routing is not None:
            self.paths.update({"routing": routing, "stock.py": HERE/"stock.py"})
        if stock is not None:
            self.paths.update({"stock": stock, "stock.py": HERE/"stock.py"})
        files = list((HERE/"generative").glob("*.py")) + [
            HERE/name for name in ("plant.py", "resources.py", "equipment.py",
                                    "orders/runtime.py", "orders/harness.py")]
        self.paths.update({str(p.relative_to(HERE)): p for p in files})
        self.raw = {k: read(p) for k, p in self.paths.items()}
        self.hashes = {k: digest(v) for k, v in self.raw.items()}


def qa(meter, candidate, artifacts):
    db, guard = meter.log, meter.guard
    code = unpack_product(candidate, artifacts)["solution.py"]
    # Independent process, fresh globals. Re-read the source contract, not L1's case list.
    functions = relations.inspection(guard.pins)
    result = meter.test("qa", code, functions, final=True)
    ok = passes(result, functions)
    db.send("observation", "QA", "L2", "Inspected", pass_all=ok, target=version(artifacts))
    proof = dict(g1=db.objects["g1"], g3=db.objects["g3"], target=version(artifacts),
                 package=digest(candidate), inspector=guard.pins.hashes["generative/worker.py"],
                 result=result, checks=version(functions))
    ref = db.put("QA", "evidence", proof)
    require(read(db.path/"evidence.json") == encode(proof), "proof write")
    require(ok, "QA denied")
    gate = dict(evidence=ref, target=version(artifacts), package=digest(candidate))
    with guard.commit("QA", "accept"):
        db.put("QA", "gate", gate)
        db.send("control", "QA", "L2", "ProductAccepted", **gate)


def authorize(db, guard, candidate):
    with guard.commit("Release", "authorize"):
        g3 = decode(read(db.path/"g3.json"))
        gate = decode(read(db.path/"gate.json"))
        proof = decode(read(db.path/"evidence.json"))
        functions = relations.inspection(guard.pins)
        require(gate == dict(evidence=version(proof), target=version(g3["artifacts"]),
                             package=digest(candidate)) and proof["package"] == gate["package"]
                and gate["target"] == proof["target"] and proof["g3"] == version(g3)
                and proof["g1"] == db.objects["g1"] and proof["checks"] == version(functions)
                and proof["inspector"] == guard.pins.hashes["generative/worker.py"]
                and passes(proof["result"], functions), "release denied")
        unpack_product(candidate, g3["artifacts"])
        permit = db.put("Release", "permit", dict(gate=version(gate), package=digest(candidate)))
        db.send("governance", "Release", "Dispatch", "Permitted", permit=permit)


def check_proposal(meter, plan):
    events = [decode(line) for line in read(meter.log.path/"events.jsonl").splitlines()]
    calls = [e for e in events if e["event"] == "Inference"]
    require(len(calls) == meter.totals["calls"] == meter.totals["plan_calls"]
            and all(e["sender"] == "XRI" and e["to"] == "L3" and e["details"]["node"] == "plan"
                    for e in calls), "plan authority")
    proposal = None
    if calls:
        last = calls[-1]["details"]
        require(last["state"] == "ok", "missing proposal")
        proposal = decode(last["response"]["text"].encode())
    require(version(plan["proposal"]) == version(proposal), "substituted proposal")


def traditional(meter, order, request, specs, states, first, normalization, route, execution, selection, g1):
    db, guard = meter.log, meter.guard
    api = order.get("interface")
    route = planning.select(route, api)
    authorized_loop = meter.loop
    plan = planning.design(meter, request, specs, route, api)
    # Verify the executable definition at the L3 dispatch boundary, even for a replacement designer.
    check_proposal(meter, plan)
    original = decode(guard.pins.raw["order"])
    expected = planning.approve(route, plan["proposal"], planning.intake(original, request),
                                original.get("interface"), meter.bank, meter.totals["plan_calls"])
    require(version(plan) == version(expected) and meter.totals["plan_ok"], "unapproved definition")
    require(normalization in {"prefix-v1", "bound-v2"}, "installation")
    plan = relations.bind(plan, guard.pins)
    plan["normalization"] = normalization
    require(meter.loop == authorized_loop, "unauthorized loop")
    plan["quality_loop"] = authorized_loop
    plan["plugins"] = plugins.manifest(selection)
    g2 = db.put("L3", "g2", dict(g1=g1, **plan))
    db.send("control", "L3", "L2", "dispatch", plan=g2)
    execution.update(plan)
    try:
        module, lineage = workflow.supervise(meter, request, plan.get("parts", specs),
                                             plan, states, first, selection)
    except Halt as exc:
        db.send("observation", "L2", "L3", "ReviewGraph", g2=g2, states=dict(states),
                reason=str(exc), accepted=[n for n in states if states[n] == "Accepted"])
        raise
    return module, lineage, g2


def produce(meter, order, request, specs, states, first, normalization, route, execution, selection):
    db, guard = meter.log, meter.guard
    obj = dict(goal="checked local solution.py", value=1, limits=LIMITS, seed=meter.seed,
               equipment=meter.model.profile)
    parent = db.put("L4", "objective", obj)
    db.send("control", "L4", "L3", "Start", objective=parent)
    g1 = db.put("L3", "g1", dict(parent=parent, request=request, functions=list(specs.values()),
                               products=["solution.py"], inputs=guard.pins.hashes,
                               ac=relations.criteria(guard.pins)))
    if selection.harness in plugins.SYNTHESIS:
        module, lineage, g2 = synthesis.run(meter, order, specs, g1, states, first, selection)
    else:
        module, lineage, g2 = traditional(meter, order, request, specs, states, first,
                                          normalization, route, execution, selection, g1)
    require(len(module.encode()) <= 24000, "module size")
    candidate = package({"solution.py": module})
    artifacts = {"solution.py": digest(module.encode())}
    with guard.commit("L1", "integrate"):
        db.put("L1", "g3", dict(g2=g2, lineage=lineage, artifacts=artifacts))
    db.send("observation", "L2", "L3", "Produced", target=version(artifacts))
    db.send("control", "L2", "QA", "inspect", target=version(artifacts))
    qa(meter, candidate, artifacts)
    states["qa"] = "Accepted"
    authorize(db, guard, candidate)
    return candidate


def submit(plant, name, request, attachment, model, seed=71, *, arm="B", policy="auto",
           normalization="bound-v2", loop=None, route="auto", selection=plugins.Selection(),
           expected_attachment=None, assurance=None, expected_assurance=None, spent_ns=0,
           expected_stock=None, routing=None, expected_routing=None):
    """A is a measurement-only flat agent. The order CLI always uses B."""
    require(type(spent_ns) is int and 0 <= spent_ns < LIMITS["seconds"] * 10**9, "preparation budget")
    start = time.monotonic() - spent_ns/1e9
    with plant.lock("worker", False):
        require(arm in {"A", "B"} and type(seed) is int and 0 <= seed < 2**31, "run settings")
        if loop is None:
            loop = "e5" if arm == "B" and normalization == "bound-v2" else "e4"
        require(loop == "e4" or (loop == "e5" and arm == "B" and normalization == "bound-v2"),
                "incompatible quality loop")
        dest = plant.runs/safe_id(name)
        require(not dest.exists() and not dest.is_symlink(), "duplicate id")
        private = copy(plant)
        private.runs = folder(plant.root/".pending")
        transfer = (type(selection) is plugins.Selection and type(selection.harness) is str
                    and selection.harness in plugins.TRANSFER)
        pins = Inputs(attachment, assurance, plant.root/"stock.json" if transfer else None, routing)
        db = Ledger(private, name)
        guard = Guard(db, pins)
        guard.deadline = start + LIMITS["seconds"]
        meter = None
        states, first, specs, execution = {}, {}, {}, {}
        reason, status = "", "Blocked"
        try:
            guard.check()
            require(expected_attachment is None or expected_attachment == pins.hashes["order"],
                    "attachment changed before intake")
            require(expected_assurance is None or expected_assurance == pins.hashes.get("assurance"),
                    "changed QA contract")
            if routing is not None or expected_routing is not None:
                from .dispatch import authorize as authorize_route
                require(expected_routing and expected_routing == pins.hashes.get("routing")
                        and expected_attachment and expected_assurance and arm == "B"
                        and route == "single" and loop == "e5", "dispatch scope")
                authorize_route(pins, selection, model.profile, seed)
            require(assurance is None or arm == "B", "requires independent inspection")
            require((transfer and expected_stock == pins.hashes["stock"]
                     and expected_assurance and decode(pins.raw["assurance"])["contract"] == "examples/1")
                    or (not transfer and expected_stock is None), "unapproved transfer")
            if transfer:
                from ..stock import current
                with plant.lock("boundary"):
                    current(plant, expected_stock)
            require(policy in ("auto", "自動", "自動（CPEに一任）"), "policy")
            order = decode(pins.raw["order"])
            specs = planning.intake(order, request)
            external = "interface" in order
            require(not external or (arm == "B" and loop == "e5"), "external control")
            require(selection == plugins.Selection() or
                    (arm == "B" and loop == "e5" and normalization == "bound-v2"), "unsupported plugins")
            if arm == "B":
                db.send("data", "L4", "L3", "PluginSet", record=plugins.manifest(selection))
                if plugins.contest(selection) or selection.harness in plugins.SINGLE_ONLY:
                    require(external and planning.select(route, order["interface"]) == "single",
                            "candidate contract")
                plugins.ready(selection)
            meter = Meter(guard, model, seed, loop, external)
            db.send("data", "Owner", "L3" if arm == "B" else "Agent", "intake",
                    attachment=pins.hashes["order"], request=version(request), arm=arm)
            if arm == "A":
                module = workflow.baseline(meter, request, specs, first)
                candidate = package({"solution.py": module})
            else:
                candidate = produce(meter, order, request, specs, states, first, normalization,
                                    route, execution, selection)
            with guard.commit("Dispatch", "provide"):
                save_new(db.path/"delivery.zip", candidate)
                db.send("data", "Dispatch", "Owner", "Delivered", package=digest(candidate))
            status = "Delivered"
        except (Halt, ValueError, TypeError, LookupError, OSError, RecursionError) as exc:
            status = exc.status if isinstance(exc, Halt) else "Blocked"
            reason = str(exc) if isinstance(exc, Halt) else type(exc).__name__
            db.send("governance", "GOV", "L4" if arm == "B" else "Agent", "interlock",
                    reason=reason, status=status)
            for k in states:
                if states[k] == "Running":
                    states[k] = status
        if meter is None:
            meter = Meter(guard, model, seed, loop)
        if first and (arm == "A" or first.keys() == execution.get("parts", specs).keys()):
            save_new(db.path/"first.py", workflow.assemble(execution, first).encode())
        if arm == "B":
            db.put("L2", "instance", dict(id=name, nodes=states, g2=db.objects.get("g2")))
        stats = dict(task=attachment.stem, arm=arm, seed=seed, status=status, reason=reason,
                     first=status == "Delivered" and not meter.totals["repairs"],
                     attachment=pins.hashes["order"], profile=version(model.profile), **meter.totals)
        ref = db.put("L3", "summary", stats)
        if arm == "B":
            db.send("observation", "L3", "IMP", "outcome", summary=ref, status=status)
            db.put("L4", "decision", dict(summary=ref, next="Continue" if status == "Delivered"
                                         else "Review"))
        else:
            # Ledger.audit requires an end marker. No control signal goes back to the agent.
            db.put("L4", "decision", dict(summary=ref, next="EndOfMeasurement"))
        db.seal()
        sealed = audit(db.path)
        if status == "Delivered" and arm == "B":
            from .verify import check
            check(db.path, pins, request, model.profile)
        with plant.lock("boundary"):
            if status == "Delivered":
                guard.check()
                if transfer:
                    current(plant, expected_stock)
                db.verify()
                require(read(db.path/"delivery.zip") == candidate, "package drift")
            else:
                require("delivery.zip" not in sealed, "dispatch quarantined")
            require(audit(db.path) == sealed, "changed after seal")
            db.path.rename(dest)
            sync_dir(plant.runs)
        return stats
