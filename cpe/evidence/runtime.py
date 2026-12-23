"""Submit a version-bound evidence order. No access to a rubric from the planner."""
from copy import copy, deepcopy
import subprocess
import time

from ..plant import (HERE, Guard, Halt, Ledger, Pins, audit, decode, digest, encode, folder,
                     read, require, safe_id, save_new, sync_dir, version)
from ..generative.llama import approved
from ..orders.harness import propose
from ..orders.runtime import inspect, package, release
from ..orders.supervisor import supervise
from . import documents, planning
from .equipment import Cell, LIMITS, ROOT


class Inputs(Pins):
    def __init__(self, attachment, policy=None):
        self.paths = {"order": attachment, "inspector": ROOT/"inspector.py",
                      "properties.py": ROOT/"reviewer.py"}
        files = list(ROOT.glob("*.py"))
        for name in ("plant", "methods", "resources", "equipment", "generative/equipment", "generative/llama",
                     "orders/engine", "orders/supervisor", "orders/harness", "orders/runtime", "orders/planning"):
            files.append(HERE/(name+".py"))
        self.paths.update({str(src.relative_to(HERE)): src for src in files})
        if policy is not None:
            self.paths["policy"] = policy
        self.raw = {k: read(p) for k, p in self.paths.items()}
        self.hashes = {k: digest(v) for k, v in self.raw.items()}


def produce(cell, order, mode, rules, review, states, stats):
    db, pins = cell.log, cell.guard.pins
    contract = documents.validate(order)
    objective = db.put("L4", "objective", dict(limits=LIMITS, equipment=cell.model.profile,
                                               goal="checked cited document", mode=mode, seed=cell.seed))
    db.send("control", "L4", "L3", "Start", objective=objective)
    ref = db.put("L3", "g1", dict(parent=objective, request=order["request"], inputs=pins.hashes,
                                    products=contract["products"], review=review,
                                    conditions=["distinct", "verbatim", "supported", "complete"]))
    ranking = cell.perform("L3", "rank", "context", order)
    plan = planning.design(deepcopy(contract), deepcopy(ranking), mode, deepcopy(rules))
    require(version(ranking) == version(documents.rank(order)), "unbound ranking")
    require(version(order) == version(decode(pins.raw["order"])), "source drift")
    planning.validate(plan, contract, ranking, mode, rules, cell)
    with cell.guard.commit("L3", "approve"):
        g2 = db.put("L3", "g2", dict(g1=ref, **plan))
        db.send("control", "L3", "L2", "dispatch", plan=g2)
    cell.totals["plan_ok"] = True
    # Reuse the same dependency, work, retirement and integration controls as E19.
    products = supervise(db, cell, order, contract, plan["steps"], plan["schedule"], stats,
                         states, min, propose, family=documents)
    candidate = package(products)
    save_new(db.path/"candidate.zip", candidate)
    return contract, products


def submit(plant, name, attachment, model, *, mode, review_file, review_pin, review_key,
           expected_order, expected_review, policy=None, expected_policy=None):
    with plant.lock("worker", False):
        start = time.monotonic_ns()
        dest = plant.runs/safe_id(name)
        require(not dest.exists() and not dest.is_symlink(), "duplicate order")
        staging = copy(plant)
        staging.runs = folder(plant.root/".pending")
        pins = Inputs(attachment, policy)
        approval = dict(pin=review_pin, key=safe_id(review_key), order=expected_order)
        approved(model.profile)
        db = Ledger(staging, name)
        guard = Guard(db, pins)
        guard.deadline = start/1e9 + LIMITS["seconds"]
        cell = Cell(guard, model, (review_file, review_pin, review_key))
        stats = dict(attempts=0, defects=0, rework=0)
        states, reason, status = {}, "", "Blocked"
        try:
            guard.check()
            require(version(approval) == expected_review and pins.hashes["order"] == expected_order and type(review_pin) is str
                    and len(review_pin) == 64 and review_pin.isalnum(), "unapproved review")
            require(cell.model.profile["id"] == "qwen3-4b-instruct-2507-q4_0", "unsupported station")
            require(expected_policy == pins.hashes.get("policy"), "unapproved method")
            rules = None if policy is None else decode(pins.raw["policy"])
            require(policy is None or type(rules) is dict, "bad policy")
            order = decode(pins.raw["order"])
            if mode == "index":
                del cell.bank.items[model.profile["id"]]
            contract, products = produce(cell, order, mode, rules, approval, states, stats)
            candidate = inspect(db, cell, order["request"], order, contract, products)
            require(read(db.path/"candidate.zip") == candidate, "changed submission")
            states["qa"] = "Accepted"
            release(db, guard, candidate)
            status = "Delivered"
        except (Halt, ValueError, OSError, TypeError, LookupError, RecursionError,
                subprocess.SubprocessError) as exc:
            reason = str(exc) if isinstance(exc, Halt) else type(exc).__name__
            status = exc.status if isinstance(exc, Halt) else "Blocked"
            for key in states:
                if states[key] == "Running":
                    states[key] = status
            db.send("governance", "GOV", "L4", "interlock", reason=reason, status=status)
        db.put("L2", "instance", dict(id=name, nodes=states, g2=db.objects.get("g2")))
        row = dict(attachment=pins.hashes["order"], mode=mode, reason=reason, status=status,
                   charges=guard.calls, **stats, **cell.totals)
        summary = db.put("L3", "summary", row)
        db.send("observation", "L3", "IMP", "outcome", summary=summary)
        db.put("L4", "decision", dict(summary=summary, next="Continue" if status == "Delivered" else "Review"))
        db.seal()
        sealed = audit(db.path)
        with plant.lock("boundary"):
            db.verify()
            if status == "Delivered":
                guard.check()
                require(read(db.path/"delivery.zip") == candidate, "release drift")
            else:
                require("delivery.zip" not in sealed, "delivery quarantine")
            require(sealed == audit(db.path), "sealed contents")
            db.path.rename(dest)
            sync_dir(plant.runs)
        return row
