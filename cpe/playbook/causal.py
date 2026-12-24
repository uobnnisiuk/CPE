"""Ask for commitments in a goal-directed view. Never invent, add or discard steps."""
from copy import deepcopy
import json

from ..plant import require
from ..resources import Device, Need
from . import problem as p

MAP = Need("inspect-options", "relations", "dependencies/1", "optimistic", "production")
ORDER = Need("order-commitments", "scheduler", "precedence/1", "permutation", "production")
LIMIT = 256


def alternatives(order, available, goal, avoid):
    """Relaxed reachability ignores deletions and cost. Filter impossible signals.
    Work backwards over ALL possible achievers. No shortest path or plan extraction.
    """
    now = set(available)
    changed = True
    while changed:
        before = len(now)
        for a in order["actions"]:
            if set(a["needs"]) <= now:
                now.update(a["adds"])
        changed = len(now) > before
    feasible = [a for a in order["actions"] if set(a["needs"]) <= now]
    stable = set(available).difference(*(a["drops"] for a in feasible))
    targets, avoid = set(goal)-stable, set(avoid)
    useful = []
    for _ in range(len(feasible)):
        old = len(useful)
        for a in feasible:
            if (a["id"] not in useful and (targets.intersection(a["adds"])
                                           or avoid.intersection(a["drops"]))):
                useful.append(a["id"])
                targets.update(set(a["needs"]) - stable)
        if old == len(useful):
            break
    return useful


def probe(order):
    base = set(order["initial"])
    prep = alternatives(order, base, order["handoff"], [])
    index = {a["id"]: a for a in order["actions"]}
    possible = base.union(*(index[k]["adds"] for k in prep))
    # Optional effects of prep are not guaranteed after handoff.
    menus = {p.PREP: prep}
    for case in order["cases"]:
        keys = alternatives(order, possible.union(case["signal"]),
                            case["goal"], case["avoid"])
        # A fresh demand can also be met after the reveal.
        others = alternatives(order, base.union(order["handoff"], case["signal"]),
                              case["goal"], case["avoid"])
        menus[case["id"]] = sorted(set(keys+others))
    consumed = {a["id"]: sorted(set(a["drops"]) & set().union(
        *(index[k]["needs"] for row in list(menus.values())[1:] for k in row)))
                for a in order["actions"] if a["id"] in prep and a["drops"]}
    return dict(menus=menus, shared_risks={k: v for k, v in consumed.items() if v})


def context(order, hints, last, attempt):
    ids = {a["id"]: a for a in order["actions"]}
    menus = hints["menus"]

    def fmt(names):
        return ",".join(sorted(names)) or "none"

    lines = [order["request"],
             "Design a conditional plan. Choose action IDs. The tool will sort them, but NEVER add or remove one.",
             "Use the fewest needed actions. For every goal pick one producer, then include ALL missing prerequisites.",
             "For every forbidden fact you have or create, include an action that removes it.",
             "Each path = prep ONCE + just one branch. Each ID at most once per path.",
             f'Budget per path {order["budget"]}. Prep must work for ALL branches. Defer other work.',
             "Initially "+fmt(order["initial"])+". Other facts absent."]
    if hints["shared_risks"]:
        lines.append("Risk: avoid prep choices consuming later requirements: " +
                     json.dumps(hints["shared_risks"], sort_keys=True))
    for key, goal, signal, avoid in [(p.PREP, order["handoff"], [], [])]+[
            (c["id"], c["goal"], c["signal"], c["avoid"]) for c in order["cases"]]:
        lines.append(f"\n{key}: " + ("before any signal" if key == p.PREP else
                                   "after prep, add "+fmt(signal)) +
                     f". Need {fmt(goal)}; forbid {fmt(avoid)}.")
        for name in menus[key]:
            a = ids[name]
            drop = " REMOVE "+fmt(a["drops"]) if a["drops"] else ""
            lines.append(f'{name}: gives {fmt(a["adds"])}{drop}, needs {fmt(a["needs"])}, cost {a["cost"]}')
    failures = {k: r["defect"] for k, r in last["observations"].items() if r["defect"]}
    if attempt > 1:
        lines.append("Last choices: "+json.dumps(last["proposed"], separators=(",", ":")))
    lines.append("Prior failure: "+json.dumps(failures, separators=(",", ":")))
    lines.append("Return a fresh list for every part. Include prerequisites; avoid optional actions.")
    # Scope limitation is enforced again before the scheduling tool can run.
    schema = p.schema(order, p.slots(order))
    for key, allowed in menus.items():
        sequence = dict(type="array", items=dict(type="string", enum=allowed or sorted(ids)),
                        maxItems=max(len(allowed), 1))
        schema["properties"][key] = sequence if allowed else {"const": []}
    return dict(format="json", text="\n".join(lines), schema=schema)


def sequence(order, selected):
    """Stable bounded permutation search. The model owns every action choice.
    Find an executable ordering, not the goal. Never prune a nominated action.
    """
    by_id = {a["id"]: a for a in order["actions"]}
    total = 0

    def arrange(names, facts):
        nonlocal total
        seen = set()

        def visit(todo, have):
            nonlocal total
            if not todo:
                return []
            key = (todo, have)
            if total >= LIMIT or key in seen:
                return None
            seen.add(key)
            total += 1
            for i, name in enumerate(todo):
                row = by_id[name]
                if set(row["needs"]) <= have:
                    updated = have.difference(row["drops"]).union(row["adds"])
                    tail = visit(todo[:i]+todo[i+1:], updated)
                    if tail is not None:
                        return [name]+tail
            return None

        return visit(tuple(names), frozenset(facts)) or names

    base = set(order["initial"])
    result = {p.PREP: arrange(selected[p.PREP], base)}
    for name in result[p.PREP]:
        row = by_id[name]
        if not set(row["needs"]) <= base:
            break
        base.difference_update(row["drops"])
        base.update(row["adds"])
    for case in order["cases"]:
        key = case["id"]
        result[key] = arrange(selected[key], base.union(case["signal"]))
    return dict(proposed=result, visited=total)


def schedule(cell, order, selected, hints):
    for k, ids in selected.items():
        require(set(ids) <= set(hints["menus"][k]), "out of scope")
    answer = cell.tool("L3", ORDER, deepcopy(order), deepcopy(selected))
    result = answer["proposed"]
    require(type(answer["visited"]) is int and 0 <= answer["visited"] <= LIMIT and result.keys() == selected.keys()
            and all(sorted(result[k]) == sorted(v) for k, v in selected.items()), "changed nomination")
    return result


SCHEDULER = Device("permutation/1", ORDER, frozenset({"L3"}), sequence)
DEVICES = (Device("causal-probe/1", MAP, frozenset({"L3"}), probe), SCHEDULER)
