"""Bounded generation, simulation and replanning; no inference or release authority here."""
from copy import deepcopy

from ..plant import Halt, decode, require, version
from . import causal, conflict, intent, problem as p


def scope(mode, order, last, previous):
    keys = p.slots(order)
    if not last:
        return "design", keys
    if mode == "agent":
        return "rewrite", keys
    failed = [k for k in keys if last["observations"].get(k, {}).get("defect")]
    if p.PREP in failed:
        return "redesign", keys
    # Reopen the handoff after one unsuccessful local repair. A common decision
    # can be valid by itself and still make a contingency impossible.
    if previous and last["strategy"] == "patch" and set(failed) >= {
            k for k, v in previous["observations"].items() if v["defect"]}:
        return "redesign", keys
    return "patch", failed


def message(order, last, strategy, keys):
    text = p.instructions(order)
    if last:
        import json
        defects = {k: v for k, v in last["observations"].items() if v["defect"]}
        text += "\nPrevious proposal: "+json.dumps(last["proposed"], separators=(",", ":"))
        text += "\nSimulator reports (state at first error): "+json.dumps(defects, separators=(",", ":"))
        if strategy == "patch":
            text += ("\nKeep prep and passed branches unchanged. Replace ONLY the failed branch lists."
                     " Restart each from the handoff, not the error state.")
        elif strategy == "redesign":
            text += ("\nReconsider prep. An early choice can make a later goal impossible."
                     " Try a different route. Submit all lists.")
        else:
            text += ("\nFix the errors. Change prep if needed. Keep successful steps when compatible."
                     " Return the full plan.")
    text += "\nGive JSON lists for: " + ", ".join(keys)
    return dict(format="json", schema=p.schema(order, keys), text=text)


def approve(order, parent, proposal, target, strategy, g1):
    # Model strings can designate only data transitions. This approval is for
    # simulation. The independent inspector still has to qualify the product.
    keys = p.slots(order)
    require(p.valid(order, proposal, target) and target
            and (target == keys or (parent and strategy == "patch" and p.PREP not in target)),
            "proposal scope")
    actions = {**(parent["proposed"] if parent else {}), **proposal}
    require(p.valid(order, actions, keys), "incomplete proposal")
    jobs = {}
    for k in keys:
        deps = [] if k == p.PREP else [jobs[p.PREP]["pin"]]
        definition = dict(scope=k, inputs=deps, actions=actions[k], g1=g1,
                          device="state-simulator/1", gate="handoff" if k == p.PREP else "terminal")
        jobs[k] = dict(pin=version(definition), **definition)
    return dict(g1=g1, parent=parent["ref"] if parent else None, strategy=strategy,
                target=target, nodes=jobs, proposed=actions, gate="all-paths/1")


def supervise(cell, order, graph, parent):
    """Validate the execution instance separately from planning and product QA."""
    states, observations, retained = {}, {}, []
    before = parent["nodes"] if parent else {}
    invalid = [k for k, row in before.items() if row["pin"] != graph["nodes"][k]["pin"]]
    for key in p.slots(order):
        node = graph["nodes"][key]
        if key != p.PREP and states[p.PREP] != "Accepted":
            states[key] = "Waiting"
        elif (cell.mode != "agent" and key in before and key not in invalid
              and parent["states"][key] == "Accepted"):
            retained.append(key)
            states[key] = "Accepted"
            observations[key] = parent["observations"][key]
        else:
            states[key] = "Ready"
    results = cell.simulate(order, graph["proposed"], observations)
    for key, result in results.items():
        states[key] = "Rejected" if result["defect"] else "Accepted"
    cell.totals["reused"] += len(retained)
    return dict(**graph, ref=version(graph), observations=results, states=states,
                retained=retained, invalidated=invalid)


def run(cell, order, g1, history):
    candidate, reason = None, "attempt limit"
    for attempt in range(3):
        last = history[-1] if history else None
        guided = last is not None and cell.mode == "causal"
        assign = last is not None and cell.mode in ("intent", "conflict")
        inspect = attempt == 2 and cell.mode == "conflict"
        report = cell.tool("L3", conflict.PROBE, order, last) if inspect else None
        editing = inspect and bool(report["alerts"])
        if editing:
            strategy, keys = "edit", p.slots(order)
            hints = report["board"]
            context = conflict.context(order, last, report)
        elif assign:
            strategy, keys = ("assign" if attempt == 1 else "revise"), p.slots(order)
            hints = report["board"] if inspect else cell.tool("L3", intent.BOARD, order)
            if not hints["questions"] and attempt > 1:
                reason = "no alternative method"
                break
            context = intent.context(order, hints, last, attempt) if hints["questions"] else None
        elif guided:
            strategy, keys = ("map" if attempt == 1 else "remap"), p.slots(order)
            hints = cell.tool("L3", causal.MAP, order)
            context = causal.context(order, hints, last, attempt)
        else:
            strategy, keys = scope(cell.mode, order, last, history[-2] if len(history) > 1 else None)
            context = message(order, last, strategy, keys)
        replan = strategy in ("redesign", "map", "assign") and cell.totals["plan_calls"] < 2
        role = "L3" if not attempt or replan else "L1"
        if attempt:
            cell.totals["repairs"] += 1
        if context is None:
            proposal = {}
        else:
            raw = cell.complete(role, strategy, context, 280)
            try:
                proposal = decode(raw.encode())
            except (ValueError, RecursionError):
                raise Halt("malformed proposal") from None
        if editing:
            proposal = conflict.apply(last, report, proposal)
        elif assign:
            intent.validate(hints, proposal)
            nomination = cell.tool("L3", intent.LINK, deepcopy(order), deepcopy(hints), deepcopy(proposal))
            proposal = intent.check(hints, proposal, nomination)
        if assign or guided:
            require(p.valid(order, proposal, keys), "invalid commitments")
            proposal = causal.schedule(cell, order, proposal, hints)
            if editing:
                for key in keys:
                    if key not in report["alerts"]:
                        proposal[key] = last["proposed"][key]
        graph = approve(order, last, proposal, keys, strategy, g1)
        with cell.guard.commit("L3", "approve simulation"):
            cell.log.send("control", "L3", "L2", "Execute", graph=version(graph),
                          parent=graph["parent"], strategy=strategy, attempt=attempt+1)
        state = supervise(cell, order, graph, last)
        history.append(state)
        cell.log.send("observation", "L2", "L3", "Progress", graph=state["ref"],
                      observations=state["observations"], retained=state["retained"],
                      invalidated=state["invalidated"])
        if all(status == "Accepted" for status in state["states"].values()):
            candidate = p.product(order, state["proposed"])
            reason = ""
            break
    return history, candidate, reason
