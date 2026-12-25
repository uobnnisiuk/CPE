"""A bounded policy production cell, with E4 metering and replay of the actual calls."""
from copy import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import time

from ..plant import (HERE, Guard, Halt, Ledger, Pins, Plant, audit, decode, digest, encode,
                     folder, read, require, save_new, sync_dir, version)
from ..generative.equipment import LIMITS, Meter
from ..generative.llama import Local
from ..generative.witness import Transcript
from ..resources import Device, Need
from . import causal, conflict, intent, inspector, loop, problem


SIM = Need("simulate", "state", "paths/1", "diagnostic", "production")
QA = Need("qualify", "policy", "policy/1", "all-paths/1", "independent")
MODES = ("agent", "adaptive", "causal", "intent", "conflict")


class Inputs(Pins):
    def __init__(self, root):
        base = HERE/"playbook"
        files = [*base.glob("*.py"), *(HERE/n for n in (
            "plant.py", "equipment.py", "resources.py", "generative/equipment.py",
            "generative/llama.py", "generative/witness.py"))]
        self.paths = {"order": root/"input.json", **{str(f.relative_to(HERE)): f for f in files}}
        self.raw = {k: read(p) for k, p in self.paths.items()}
        self.hashes = {k: digest(v) for k, v in self.raw.items()}


def phases(order, steps, retained):
    rows = dict(retained)
    for key in problem.slots(order):
        if key not in rows:
            rows[key] = problem.simulate(order, key, steps[key], rows.get(problem.PREP))
        if key == problem.PREP and rows[key]["defect"]:
            break
    return rows


class Cell(Meter):
    def __init__(self, guard, model, mode):
        super().__init__(guard, model, 71, "e5")
        self.mode = mode
        methods = (*intent.DEVICES, causal.SCHEDULER)
        extra = {"causal": causal.DEVICES, "intent": methods, "conflict": (*methods, conflict.DEVICE)}
        for device in [*extra.get(mode, ()),
                       Device("state-simulator/1", SIM, frozenset({"L1"}), phases),
                       Device("policy-inspector/1", QA, frozenset({"QA"}), inspector.inspect)]:
            self.bank.items[device.identity] = device

    def tool(self, role, need, *args):
        require(self.totals["tools"] < self.inference_limits["tools"], "tool budget")
        tool = self.bank.allocate(self.guard, need, role)
        start = time.monotonic_ns()
        self.totals["tools"] += 1
        outcome = tool.run(*args)
        elapsed = time.monotonic_ns()-start
        self.totals["test_ns"] += elapsed
        self.log.send("observation", "XRI", role, "Tool", call=self.guard.calls, elapsed_ns=elapsed,
                      device=tool.identity, inputs=version(args), result=outcome)
        self.guard.check()
        return outcome

    def simulate(self, *args):
        return self.tool("L1", SIM, *args)


def release(cell, order, candidate):
    guard, db = cell.guard, cell.log
    blob = encode(candidate)
    require(decode(read(db.path/"g3.json"))["product"] == digest(blob), "candidate drift")
    checks = cell.tool("QA", QA, decode(guard.pins.raw["order"]), decode(blob))
    proof = dict(g1=db.objects["g1"], g3=db.objects["g3"], product=digest(blob), result=checks,
                 inspector=guard.pins.hashes["playbook/inspector.py"])
    ref = db.put("QA", "evidence", proof)
    require(encode(checks) == encode(dict(verdict="Pass", checked=len(order["cases"]), errors=[])),
            "QA denied")
    with guard.commit("QA", "accept"):
        gate = db.put("QA", "gate", dict(evidence=ref, target=digest(blob)))
    with guard.commit("Release", "authorize"):
        permit = db.put("Release", "permit", dict(gate=gate, product=digest(blob)))
    with guard.commit("Dispatch", "provide"):
        save_new(db.path/"policy.json", blob)
        db.send("data", "Dispatch", "Client", "Delivered", permit=permit, product=digest(blob))


def execute(cell, order, replay=None):
    db, guard = cell.log, cell.guard
    goal = db.put("L4", "objective", dict(limits=LIMITS, seed=cell.seed, installation=cell.model.profile,
                                           mode=cell.mode, attempts=3, value=1))
    g1 = db.put("L3", "g1", dict(parent=goal, inputs=guard.pins.hashes, order=order,
                                products=["policy.json"], criteria=["handoff before signal",
                                "every outcome", "one use per path", "budget", "terminal goal and exclusions"]))
    history, candidate, reason = [], None, ""
    try:
        history, candidate, reason = loop.run(cell, order, g1, history)
    except Halt as exc:
        # Normal refusals are sealed. A latched stop or deadline cannot commit a release.
        guard.check()
        if str(exc) == "equipment unavailable":
            raise
        reason = str(exc)
    graphs = [{k: step[k] for k in ("g1", "parent", "target", "nodes", "proposed",
                                   "strategy", "gate") if k in step} for step in history]
    require(all(version(g) == h["ref"] for g, h in zip(graphs, history)), "graph binding")
    graph = db.put("L3", "g2", dict(g1=g1, versions=graphs, mode=cell.mode))
    db.put("L2", "instance", dict(g2=graph, attempts=[{k: row[k] for k in
            ("ref", "states", "retained", "invalidated")} for row in history]))
    with guard.commit("L1", "integrate"):
        db.put("L1", "g3", dict(g2=graph, attempts=[dict(graph=h["ref"], results=h["observations"],
                                proposed=version(h["proposed"])) for h in history],
                                product=version(candidate) if candidate else None))
    status = "Exhausted" if reason in ("attempt limit", "token budget", "model calls") else "Blocked"
    if candidate is not None:
        try:
            release(cell, order, candidate)
            status = "Delivered"
        except Halt as exc:
            if str(exc) != "QA denied":
                raise
            reason, status = str(exc), "Blocked"
    if status != "Delivered":
        require(not (db.path/"policy.json").exists() and "permit" not in db.objects, "leak")
        db.send("governance", "GOV", "L4", "interlock", status=status, reason=reason)
    if replay is not None:
        for name, key in (("Inference", "inference_ns"), ("Tool", "test_ns")):
            cell.totals[key] = sum(e["details"]["elapsed_ns"] for e in replay if e["event"] == name)
    cell.totals["plan_ok"] = candidate is not None
    stats = dict(status=status, reason=reason, first=status == "Delivered" and len(history) == 1,
                 attempts=len(history), **cell.totals)
    ref = db.put("L3", "summary", stats)
    db.send("observation", "L3", "IMP", "outcome", summary=ref)
    db.put("L4", "decision", dict(summary=ref, next="Complete" if status == "Delivered" else "Review"))
    return stats


def stable(path):
    events = []
    for line in read(path/"events.jsonl").splitlines():
        row = decode(line)
        if row["event"] in ("Inference", "Tool"):
            t = row["details"].pop("elapsed_ns")
            require(type(t) is int and t > 0, "meter")
        events.append(row)
    return encode(events)


def replay_at(path, pins, order, mode):
    manifest = audit(path)
    events = [decode(line) for line in read(path/"events.jsonl").splitlines()]
    with TemporaryDirectory() as tmp:
        db = Ledger(Plant(Path(tmp)), "job")
        trace = Transcript(Local("q40").profile, events)
        stats = execute(Cell(Guard(db, pins), trace, mode), order, events)
        db.seal()
        rebuilt = audit(db.path)
        require(not trace.rows and stable(db.path) == stable(path) and manifest.keys() == rebuilt.keys()
                and all(manifest[k] == rebuilt[k] for k in manifest if k != "events.jsonl"),
                "policy or ledger drift")
    pins.check()
    require(manifest == audit(path), "audit drift")
    return stats


def produce(root: Path, raw: bytes, mode: str):
    start = time.monotonic()
    require(mode in MODES and len(raw) <= 32000, "installation")
    order = problem.validate(decode(raw))
    plant = Plant(root)
    with plant.lock("worker", False):
        plant.check()
        save_new(root/"input.json", raw)
        pins = Inputs(root)
        require(pins.raw["order"] == raw, "changed intake")
        stage = copy(plant)
        stage.runs = folder(root/".pending")
        db = Ledger(stage, "job")
        target = plant.runs/"job"
        require(not target.exists() and not target.is_symlink(), "duplicate run")
        guard = Guard(db, pins)
        guard.deadline = start+LIMITS["seconds"]
        with Local("q40") as model:
            guard.check()
            stats = execute(Cell(guard, model, mode), order)
        db.seal()
        snapshot = audit(db.path)
        require(replay_at(db.path, pins, order, mode) == stats, "not reproducible")
        with plant.lock("boundary"):
            guard.check()
            db.verify()
            require(audit(db.path) == snapshot, "changed after replay")
            db.path.rename(target)
            sync_dir(plant.runs)
        return stats


def verify(root: Path, raw: bytes, mode: str):
    require(mode in MODES, "installation")
    plant = Plant(root)
    with plant.lock("boundary"):
        plant.check()
        pins = Inputs(root)
        require(pins.raw["order"] == raw, "order mismatch")
        return replay_at(plant.lookup("job"), pins, problem.validate(decode(raw)), mode)
