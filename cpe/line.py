"""L4 investment, L3 planning, L2 graph supervision, L1 work contracts."""
from dataclasses import dataclass
from graphlib import TopologicalSorter
import re
import resource
import time

from .equipment import XRI, core_devices
from .resources import Bank
from .plant import (ATTEMPTS, MAX_CALLS, SECONDS, TEAMS, Guard, Halt, Ledger, Pins,
                    audit, decode, read, require, version)
from .quality import accept, release


@dataclass(frozen=True)
class Recipe:
    attempts: int = ATTEMPTS
    strategy: str = "title-first"

    def config(self):
        require(type(self.attempts) is int and 1 <= self.attempts <= ATTEMPTS, "attempts")
        require(self.strategy in ("title-first", "coverage"), "unknown recipe")
        return {"attempts": self.attempts, "strategy": self.strategy}


def validate(order):
    require(type(order) is dict and order.keys() == {"batch", "tickets"}, "order schema")
    require(isinstance(order["batch"], str) and
            re.fullmatch("[a-z][a-z0-9-]{0,31}", order["batch"]), "batch")
    rows = order["tickets"]
    require(type(rows) is list and 1 <= len(rows) <= 50, "lot size")
    for row in rows:
        require(type(row) is dict and row.keys() == {"id", "title", "detail", "minutes"}
                and type(row["id"]) is str and re.fullmatch("[A-Z][0-9]{2}", row["id"])
                and type(row["minutes"]) is int and 1 <= row["minutes"] <= 480, "ticket")
        for field in ("title", "detail"):
            s = row[field]
            require(type(s) is str and 1 <= len(s) <= 200 and s.strip()
                    and s.isprintable(), "text")
    require(len({r["id"] for r in rows}) == len(rows), "duplicate id")
    return rows


def invest(db, xri, previous):
    if previous:
        audit(previous)
        prior = decode(read(previous / "decision.json"))
        require(prior["next"] == "Continue", "L4 hold")
    objective = dict(value="one correct local dispatch", calls=MAX_CALLS, seconds=SECONDS,
                     attempts=ATTEMPTS, workers=1, trials=1, previous=previous.name if previous else None)
    db.put("L4", "objective", objective)
    hint = xri.propose("L4", "start within budget")
    require(hint == "fund", "L4 defer")
    db.send("control", "L4", "L3", "Start", **objective)
    return objective


def plan(db, xri, pins, objective, recipe):
    order = decode(pins.raw["order"])
    rows = validate(order)
    ac = dict(contract="queues-v1", exact=True, known=2, margin=1,
              oracle=pins.hashes["gold"], inspector=pins.hashes["inspector"])
    spec = db.put("L3", "g1", dict(parent=version(objective), order=order, ac=ac,
                                   inputs=pins.hashes))
    hint = xri.propose("L3", "small batch single worker")
    if hint != "serial":
        db.send("control", "L3", "L3", "fallback-serial", workers=objective["workers"])
    config = recipe.config()
    deps = {row["id"]: [] for row in rows}
    deps["pack"] = list(deps)
    deps["inspect"] = ["pack"]
    plan = dict(g1=spec, recipe=config, deps=deps, gates=["local", "independent", "proof"])
    validate_plan(plan, rows, objective)
    plan_id = db.put("L3", "g2", plan)
    db.send("control", "L3", "L2", "dispatch", plan=plan_id, workers=1)
    return order, plan


def validate_plan(plan, rows, objective):
    n = len(rows)
    # Two XRI operations per attempt, one scheduling proposal per ticket.
    require((2 * plan["recipe"]["attempts"] + 1)*n + 6 <= objective["calls"], "capacity")
    deps = plan["deps"]
    ids = {t["id"] for t in rows}
    require(set(deps) == ids | {"pack", "inspect"} and set(deps["pack"]) == ids
            and all(deps[i] == [] for i in ids) and deps["inspect"] == ["pack"]
            and plan["gates"] == ["local", "independent", "proof"], "quality plan")
    tuple(TopologicalSorter(deps).static_order())


def needs_detail(title, vocabulary):
    # Fewer than two known bigrams cannot meet the unchanged local threshold.
    return sum(title[i:i+2] in vocabulary for i in range(len(title)-1)) < 2


def context(ticket, defect, vocabulary=None):
    """L1 Harness only renders fields of this ticket. No reference labels."""
    expand = defect or (vocabulary is not None and needs_detail(ticket["title"], vocabulary))
    return ticket["title"] + (" " + ticket["detail"] if expand else "")


def agent(xri, ticket, defect, vocabulary):
    answer = xri.request("L1", "infer", context(ticket, defect, vocabulary))
    failure = xri.request("L1", "local", answer)
    return answer, failure


def execute(db, xri, contract, ticket, stats, vocabulary):
    feedback = None
    for attempt in range(1, contract["limit"] + 1):
        target = dict(node=ticket["id"], attempt=attempt, input=contract["key"])
        stats["attempts"] += 1
        try:
            answer, defect = agent(xri, ticket, feedback, vocabulary)
        except TimeoutError:
            db.send("observation", "L1", "L2", "equipment-error", **target)
            if attempt >= contract["limit"]:
                raise Halt("no qualified equipment")
            stats["recoveries"] += 1
            db.send("control", "L1", "L1", "Recovery", **target)
            continue
        db.send("data", "L1", "DB", "draft", **target, proposal=answer, defect=defect)
        if not defect:
            require(answer["label"] in TEAMS, "bad assignment")
            return dict(ticket=ticket, team=answer["label"], key=contract["key"],
                        prediction=answer, attempt=attempt, origin=db.name)
        stats["defects"] += 1
        already_full = vocabulary is not None and needs_detail(ticket["title"], vocabulary)
        if already_full or feedback == defect or attempt == contract["limit"]:
            raise Halt("stalled " + ticket["id"], "Exhausted")
        feedback = defect
        stats["rework"] += 1
        db.send("control", "L1", "L1", "WorkOrder", defect=defect,
                action="include-detail", **target)


def previous_rows(previous, batch):
    if previous is None:
        return {}
    require(decode(read(previous / "g1.json"))["order"]["batch"] == batch, "wrong batch")
    return decode(read(previous / "g3.json"))["rows"]


def supervise(db, guard, xri, order, plan, previous, stats, states):
    nodes = {t["id"]: t for t in order["tickets"]}
    old = previous_rows(previous, order["batch"])
    keys = {k: version([t, guard.pins.hashes["model"], plan["recipe"], "margin-v1"])
            for k, t in nodes.items()}
    reusable = {k for k, v in old.items() if keys.get(k) == v["key"]}
    db.put("L2", "validity", dict(parent=previous.name if previous else None,
                                  invalidate=sorted(old.keys()-reusable) +
                                  (["pack", "inspect"] if previous else []),
                                  eligible=sorted(reusable)))
    vocabulary = None
    if plan["recipe"]["strategy"] == "coverage":
        corpus = decode(guard.pins.raw["model"])["L1"]
        vocabulary = {doc[i:i+2] for docs in corpus.values() for doc in docs
                      for i in range(len(doc)-1)}
    rows = {}
    for node in TopologicalSorter(plan["deps"]).static_order():
        deps = plan["deps"][node]
        require(all(states[k] in ("Accepted", "Reused") for k in deps), "dependency")
        states[node] = "Running"
        if node == "inspect":
            db.send("control", "L2", "QA", "inspect", target=version(product))
            return product
        if node == "pack":
            db.send("control", "L2", "L1", "integrate", refs=[version(rows[k]) for k in deps])
            product = xri.request("L1", "pack", order["batch"], list(rows.values()))
            db.send("data", "L0", "L1", "Generated", target=version(product))
            require(sum(len(q["tickets"]) for q in product["queues"]) == len(nodes)
                    and sum(q["minutes"] for q in product["queues"])
                    == sum(t["minutes"] for t in nodes.values()), "local totals")
            with guard.commit("L1", "integrate"):
                db.put("L1", "g3", dict(g2=version(plan), rows=rows, product=product,
                                        depends={k: version(rows[k]) for k in deps}))
                states[node] = "Accepted"
                db.send("observation", "L1", "L2", "StageAccepted", target=version(product))
            db.send("observation", "L2", "L3", "Produced", target=version(product))
            continue
        hint = xri.propose("L2", "unchanged valid match" if node in reusable else "new input missing")
        if hint == "reuse" and node in reusable:
            rows[node] = old[node]
            states[node] = "Reused"
            stats["reused"] += 1
            db.send("data", "L2", "L1", "reuse", node=node, ref=version(old[node]))
            continue
        contract = dict(node=node, key=keys[node], limit=plan["recipe"]["attempts"],
                        allowed=["infer", "local"], quality="margin-v1")
        db.send("control", "L2", "L1", "classify", **contract)
        data = execute(db, xri, contract, nodes[node], stats, vocabulary)
        with guard.commit("L1", "accept-" + node):
            rows[node] = data
            states[node] = "Accepted"
            db.send("observation", "L1", "L2", "Accepted", node=node, ref=version(data))


def cpu():
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time() + child.ru_utime + child.ru_stime


def decide(summary):
    if summary["status"] != "Delivered" or summary["calls"] > MAX_CALLS:
        return "Hold"
    return "Review" if summary["recoveries"] > 1 else "Continue"


def run(plant, name, order_path, gold_path, recipe=Recipe(), previous=None):
    """One fresh instance. Only a completed earlier run can supply reusable rows."""
    with plant.lock("worker", False):
        start, cpu0 = time.monotonic_ns(), cpu()
        db = Ledger(plant, name)
        stats = dict(defects=0, rework=0, recoveries=0, attempts=0, reused=0)
        states = {}
        guard = xri = None
        status, reason = "Blocked", ""
        try:
            pins = Pins(order_path, gold_path)
            guard = Guard(db, pins)
            guard.check()
            xri = XRI(guard, Bank(core_devices(decode(pins.raw["model"]))))
            parent = plant.lookup(previous) if previous else None
            obj = invest(db, xri, parent)
            order, plan_def = plan(db, xri, pins, obj, recipe)
            product = supervise(db, guard, xri, order, plan_def, parent, stats, states)
            gate = accept(db, xri, guard, product, stats)
            states["inspect"] = "Accepted"
            release(db, guard, product, gate)
            status = "Delivered"
        except (Halt, OSError, ValueError, RecursionError) as exc:
            reason = str(exc) if isinstance(exc, Halt) else type(exc).__name__
            status = exc.status if isinstance(exc, Halt) else "Blocked"
            for node in states:
                if states[node] == "Running":
                    states[node] = status
            db.send("governance", "GOV", "L4", "interlock", reason=reason)
            db.send("control", "L2", "L3", "escalate", status=status, reason=reason)
        db.put("L2", "instance", dict(id=name, g2=db.objects.get("g2"), nodes=states))
        stats.update(calls=guard.calls if guard else 0, inferences=xri.inferences if xri else 0,
                     characters=xri.characters if xri else 0, status=status, reason=reason,
                     intervention=0, first_pass=status == "Delivered" and
                     stats["rework"] == stats["recoveries"] == 0,
                     elapsed_ns=time.monotonic_ns()-start, cpu_ms=round((cpu()-cpu0)*1000, 3))
        ref = db.put("L3", "summary", stats)
        db.send("observation", "L3", "L4", "performance", summary=ref, **stats)
        action = decide(stats)
        db.put("L4", "decision", dict(summary=ref, next=action, value=int(status == "Delivered")))
        db.send("control", "L4", "L3" if action == "Continue" else "Owner", action)
        db.seal()
        return stats
