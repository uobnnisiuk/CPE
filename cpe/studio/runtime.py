"""Studio cell. No model, diagnosis or author can publish a draft."""
from copy import copy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import time

from ..plant import (HERE, Guard, Halt, Ledger, Pins, Plant, audit, decode, digest, encode,
                     folder, read, require, save_new, sync_dir, version)
from ..generative.equipment import LIMITS, Meter
from ..generative.llama import Local
from ..generative.witness import Transcript
from ..playbook.runtime import Inputs, Cell, stable
from .comparison import ALL as ARMS, OPERATING, Comparison, policy
from . import assembly, instruments, lab, methods, work, desk, tables, field, impasse, library

LABS = ("openlab", "retrywhole","omittrial", "isolateunit","tracepair","comparetrial", "assembleunits", "reprobe", "exemplify","keepunit","sharedrule","usecurrent","renewlong","recombine","comparelong","learnlong","planonly","observedpair","replan","rebasefacts","testinput", "construct", "toolroom", "derive", "atelier", "synthesize", "translate","effective", "refine", "groundcase", "constructive", "compactcase", "progressive", "reconstruct", "shortcircuit","factor","sharedcase", "pivot", "relay", "fullview", "steer", "graft", "bound", "reinvest", "varylab", "catalog", "modeling", "relational", "carry", "composefacts", "recompose", "purpose","respond","outcome","retaintext","sharedtext","redirectuse","audiencefirst","readback","deliveronly")
EXPANDED = ("roam", "rederive", "grounded", "measure")


def installation(mode):
    return "q40-8k" if mode in (*LABS, *EXPANDED, *library.LINKED) else "q40"


def adapter(mode):
    return Comparison(mode) if mode in ARMS else Local(installation(mode))


MODES = (*ARMS, *LABS, *EXPANDED, *library.MODES,"agent", "contrast", "guided", "inquiry", "reconcile", "room", "wide", "supervised", "recast", "informed", "adaptive", "prospective", "rebuild", "bridge", "prior", "redirect","mirror","splice","loom","pickup","refit","compose","make","rehearse","capture","resample","accumulate","isolate","discover","occlude","longtrial","exhibit","spacious","pieces","weave","recover","frontier","amend","outline","relate","deduce","recount","align","ladder", *assembly.MODES, *desk.MODES)
BUDGET = dict(LIMITS, seconds=150)
EXTENDED = dict(LIMITS, seconds=1200, calls=12, tokens=36000, output=8000, per_call=960,
                call_seconds=160, planning_calls=4)


LARGE = dict(EXTENDED, seconds=2100, calls=24, tokens=70000, output=16000,
             tools=16, planning_calls=6)


def allocation(mode):
    if mode in ARMS:
        plan = policy(mode)
        return dict(allocation(plan), calls=3 if mode not in OPERATING and plan in ("retrywhole", "isolateunit") else 5,
                    seconds=5400, call_seconds=1200)
    if mode in ("renewlong","recombine","comparelong", "learnlong", "planonly", "observedpair","replan","rebasefacts","testinput"):
        return dict(LARGE, context=8192, calls=16, tools=48, tokens=132000, output=25600,
                    seconds=4000, per_call=1600, call_seconds=240)
    if mode=="reconstruct":
        return dict(LARGE,context=8192,calls=14,tools=30,tokens=110000,output=22000,
                    seconds=3150,per_call=1600,call_seconds=240)
    if mode in LABS:
        return dict(LARGE, context=8192, calls=10, tools=21, per_call=1600, call_seconds=240)
    if mode in library.LINKED:
        return dict(LARGE, context=8192, calls=12, tools=18, per_call=1600, call_seconds=220)
    if mode in EXPANDED:
        return dict(LARGE, context=8192, calls=14, tools=15, per_call=1400, call_seconds=210)
    if mode in ("roomier","foothold","sustain"):
        return dict(LARGE,calls=32,tokens=100000,output=24000,tools=30)
    if mode in library.MODES:
        return LARGE
    if mode in ("spacious", "pieces", "weave", "recover","frontier","amend","outline","relate","deduce","recount","align","ladder"):
        return LARGE
    require(mode in MODES, "installation")
    return EXTENDED if mode in ("room", "wide", "supervised", "recast", "informed", "adaptive", "prospective", "rebuild", "bridge", "prior", "redirect","mirror","splice","loom","pickup","refit","compose","make","rehearse","capture","resample","accumulate","isolate","discover","occlude","longtrial","exhibit","spacious","pieces","weave","recover","frontier","amend","outline","relate","deduce","recount","align","ladder", *assembly.MODES, *desk.MODES) else BUDGET


class Sources(Inputs):
    def __init__(self, root):
        super().__init__(root)
        for path in [*sorted((HERE/"studio").glob("*.py")), HERE/"generative/worker.py", HERE/"generative/formula.py", HERE/methods.SLOT, HERE/field.SLOT, HERE/impasse.SLOT]:
            key = str(path.relative_to(HERE))
            self.paths[key] = path
            self.raw[key] = read(path)
            self.hashes[key] = digest(self.raw[key])


class Studio(Meter):
    tool = Cell.tool

    def __init__(self, guard, model, mode):
        settings = OPERATING.get(mode)
        super().__init__(guard, model, settings[2] if settings else 71, "e5")
        self.style = settings[1] if settings else None
        self.arm = mode
        self.inference_limits = allocation(mode)
        self.mode = mode = policy(mode)
        self.call_timeout = self.inference_limits.get("call_seconds", 40)
        self.plan_ceiling = self.inference_limits.get("planning_calls", 2)
        self.bank.items = {
            k: replace(v, capacity=self.inference_limits["calls"])
            for k, v in self.bank.items.items() if v.spec.operation == "generate"}
        if mode in ("wide", "supervised", "recast", "informed", "adaptive", "prospective", "rebuild", "bridge", "prior", "redirect","mirror","splice","loom","pickup","refit","compose","make","rehearse","capture","resample","accumulate","isolate","discover","occlude","longtrial","exhibit","spacious","pieces","weave","recover","frontier","amend","outline","relate","deduce","recount","align","ladder", *assembly.MODES, *desk.MODES):
            self.bank.items[lab.DEVICE.identity] = lab.DEVICE
        if mode in ("roomier","foothold","sustain","discover","occlude","longtrial","exhibit","spacious","pieces","weave","recover","frontier","amend","outline","relate","deduce","recount","align","ladder"):
            from . import prototypes
            self.bank.items[prototypes.DEVICE.identity] = prototypes.DEVICE
        if mode == "isolate":
            from . import activity
            self.bank.items[activity.DEVICE.identity] = activity.DEVICE
        if mode in ("rehearse","capture"):
            from . import rehearsal
            self.bank.items[rehearsal.VARY.identity] = rehearsal.VARY
        if mode in (*EXPANDED, "compose","make","rehearse","capture","resample","accumulate","isolate","discover","occlude","longtrial","exhibit","spacious","pieces","weave","recover","frontier","amend","outline","relate","deduce","recount","align","ladder"):
            from . import compose
            self.bank.items[compose.DEVICE.identity] = compose.DEVICE
        if mode in ("splice","loom","pickup","refit"):
            from . import bench
            self.bank.items[bench.RETRY.identity] = bench.RETRY
            if mode in ("pickup","refit"):
                from . import edits
                self.bank.items[edits.DEVICE.identity] = edits.DEVICE
            if mode in ("loom","refit"):
                self.bank.items[bench.REPLAY.identity] = bench.REPLAY
        if mode == "stress":
            from . import perturb
            self.bank.items[perturb.DEVICE.identity] = perturb.DEVICE
        if mode in ("bridge", "revisit", "redirect","mirror","splice","loom","pickup","refit"):
            from . import differential, grounds
            for device in (differential.DEVICE, grounds.AXES, grounds.INDEX):
                self.bank.items[device.identity] = device
        if mode in (*desk.MODES,"prior","bridge"):
            for op, device in tables.DEVICES.items():
                if op == "python" or mode != "desk":
                    self.bank.items[device.identity] = device
            self.bank.items[field.DEVICE.identity] = field.DEVICE
        if mode in ("roomier","sustain"):
            from . import scaffold
            self.bank.items[scaffold.PROBE.identity] = scaffold.PROBE
        if mode in ("toolroom","derive","atelier","synthesize","translate","effective","refine","groundcase","constructive","compactcase","progressive","reconstruct","shortcircuit","factor","sharedcase"):
            from . import smt
            self.bank.items[smt.DEVICE.identity] = smt.DEVICE
            if settings:
                from .operating import RESERVE
                self.bank.items[RESERVE.identity] = RESERVE
        if mode in ("translate","effective","constructive","compactcase","progressive","reconstruct","shortcircuit","factor","sharedcase"):
            from . import finite
            self.bank.items[finite.DEVICE.identity] = finite.DEVICE
            self.bank.items[finite.FRONTIER.identity] = finite.FRONTIER
        if mode in LABS:
            from . import workshop
            self.bank.items[workshop.DEVICE.identity] = workshop.DEVICE
        if mode in ("catalog", "modeling", "relational", "carry", "composefacts", "recompose", "purpose","respond","outcome","retaintext","sharedtext","redirectuse","audiencefirst","readback","deliveronly"):
            for device in tables.DEVICES.values():
                self.bank.items[device.identity] = device
        if mode in library.LINKED or self.style in ("watch","refocus"):
            from . import crosscheck
            self.bank.items[crosscheck.DEVICE.identity] = crosscheck.DEVICE
        if mode in library.MODES:
            self.bank.items[library.PART.identity] = library.PART
        for device in work.DEVICES:
            self.bank.items[device.identity] = device


    def complete(self, role, node, message, maximum):
        if self.mode in ("longtrial", "exhibit", "spacious", "pieces", "weave", "recover","frontier","amend","outline","relate","deduce","recount","align","ladder") and role=="L1" and node=="prototype":
            maximum = self.inference_limits["per_call"]
        if self.mode == "room":
            maximum = 384 if role == "L3" else self.inference_limits["per_call"]
        return super().complete(role, node, message, min(maximum, self.inference_limits.get("per_call", maximum)))


def execute(cell, order, replay=None):
    require((cell.mode in ("atelier","synthesize","translate","effective","refine","groundcase","constructive","compactcase","progressive","reconstruct","shortcircuit","factor","sharedcase"))==(order["kind"]=="design"),"design installation")
    if cell.mode in LABS:
        require(cell.mode not in ("steer","bound","varylab","catalog","modeling","relational","carry","composefacts","recompose","purpose","respond","outcome","retaintext","sharedtext","redirectuse","audiencefirst","readback","toolroom","derive") or order["kind"]=="argument","inquiry installation")
        require(cell.mode not in ("relay","fullview","graft","construct","retrywhole","omittrial","isolateunit","tracepair","comparetrial","assembleunits","reprobe","exemplify","keepunit","sharedrule","usecurrent","renewlong","recombine","comparelong","learnlong","planonly","observedpair","replan","rebasefacts","testinput") or order["kind"]=="library","branch installation")
        require(order["kind"] in ("argument","design") or
                (order["kind"] == "library" and order.get("linkage")=="dag/1"),"workshop installation")
    else:
        require((cell.mode in library.LINKED)==(order.get("linkage")=="dag/1"),"linkage installation")
        require((cell.mode in library.MODES)==(order["kind"]=="library"),"library installation")
    require(cell.mode not in ("redirect","mirror","splice","loom","pickup","refit") or order["kind"]==instruments.CODE, "maintenance trial only")
    require(cell.mode in ("bridge","prior") or (order["kind"] == "investigation") == (cell.mode in desk.MODES), "incompatible installation")
    require(cell.mode not in (*EXPANDED, "deduce","recount","align","ladder") or order["kind"]=="argument","reasoning trial only")
    require(cell.mode!="occlude" or order["kind"]=="argument", "observation trial only")
    require(cell.mode!="exhibit" or order["kind"]=="argument","exhibit trial only")
    require(cell.mode not in ("weave","recover","outline","relate") or order["kind"]=="writing","source trial only")
    require(cell.mode!="isolate" or order["kind"]==instruments.CODE, "maintenance only")
    db, guard = cell.log, cell.guard
    objective = db.put("L4", "objective", dict(limits=cell.inference_limits, seed=cell.seed, installation=cell.model.profile,
                                                mode=cell.arm, permission="prepare for independent review"))
    contract = db.put("L3", "g1", dict(parent=objective, inputs=guard.pins.hashes, order=order,
                                        target=order["kind"], gate="technical and independent review"))
    steps, material, reason = [], None, ""
    try:
        material = work.run(cell, order, contract, steps)
    except (Halt, ValueError, RecursionError) as exc:
        guard.check()
        reason = str(exc) if isinstance(exc, Halt) else "invalid response"
        if reason == "equipment unavailable":
            raise
    graph = db.put("L3", "g2", dict(g1=contract, operations=[s["step"] for s in steps]))
    db.put("L2", "instance", dict(g2=graph, outputs=[s["output"] for s in steps]))
    with guard.commit("L1", "freeze revisions"):
        ref = db.put("L1", "g3", dict(g2=graph, material=material))
    status = "Blocked"
    if material:
        product = material["current"]
        checks = cell.tool("QA", work.ACCEPT, decode(guard.pins.raw["order"]), product)
        proof = dict(product=digest(product.encode()), g1=contract, g3=ref, result=checks)
        db.put("QA", "evidence", proof)
        if material.get("terminal") == "limit":
            reason = "unresolved at work limit"
        elif (checks["verdict"] == "Pass" and checks["checked"] > 0 and not checks["errors"]
                and material["diagnostic"]["verdict"] == "Pass"):
            status = "Review"
        else:
            reason = "technical inspection"
    if replay is not None:
        for name, key in (("Inference", "inference_ns"), ("Tool", "test_ns")):
            cell.totals[key] = sum(e["details"]["elapsed_ns"] for e in replay if e["event"] == name)
    stats = dict(status=status, reason=reason, **cell.totals)
    ref = db.put("L3", "summary", stats)
    db.send("observation", "L3", "IMP", "outcome", summary=ref)
    db.put("L4", "decision", dict(summary=ref, next=status))
    return stats


def replay_at(path, pins, order, mode):
    manifest = audit(path)
    events = [decode(line) for line in read(path/"events.jsonl").splitlines()]
    with TemporaryDirectory() as tmp:
        db = Ledger(Plant(Path(tmp)), "job")
        equipment = adapter(mode)
        trace = Transcript(equipment.profile, events, adapter=equipment)
        stats = execute(Studio(Guard(db, pins), trace, mode), order, events)
        db.seal()
        rebuilt = audit(db.path)
        require(not trace.rows and stable(db.path) == stable(path) and manifest.keys() == rebuilt.keys()
                and all(manifest[k] == rebuilt[k] for k in manifest if k != "events.jsonl"),
                "studio ledger drift")
    pins.check()
    require(manifest == audit(path), "audit drift")
    return stats


def produce(root: Path, raw: bytes, mode: str, *, times=None):
    return _produce(root, raw, mode, times, Studio)


def _produce(root, raw, mode, times, cell_type):
    """The offline comparison uses the same guard, sealing and replay as a normal run."""
    start = time.monotonic()
    require(mode in MODES and len(raw) <= 32000, "installation")
    order = instruments.validate(decode(raw))
    plant = Plant(root)
    with plant.lock("worker", False):
        plant.check()
        save_new(root/"input.json", raw)
        pins = Sources(root)
        require(pins.raw["order"] == raw, "changed intake")
        stage = copy(plant)
        stage.runs = folder(root/".pending")
        db = Ledger(stage, "job")
        target = plant.runs/"job"
        require(not target.exists() and not target.is_symlink(), "duplicate run")
        guard = Guard(db, pins)
        guard.deadline = start+allocation(mode)["seconds"]
        with adapter(mode) as model:
            guard.check()
            cell = cell_type(guard, model, mode)
            cell.times = times
            stats = execute(cell, order)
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
    require(mode in MODES and len(raw) <= 32000, "installation")
    plant = Plant(root)
    with plant.lock("boundary"):
        plant.check()
        pins = Sources(root)
        require(pins.raw["order"] == raw, "order mismatch")
        return replay_at(plant.lookup("job"), pins, instruments.validate(decode(raw)), mode)
