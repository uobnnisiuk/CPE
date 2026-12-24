"""An action inventory is data. No identifiers name plugins, programs, files or devices."""
import re
from ..plant import require, version

PREP = "prep"


def validate(order):
    def symbol(t):
        return type(t) is str and t != PREP and re.fullmatch("[a-z][a-z0-9_]{0,17}", t)

    def names(seq, low, high):
        require(type(seq) is list and low <= len(seq) <= high and all(map(symbol, seq))
                and len(set(seq)) == len(seq), "vocabulary")
        return set(seq)

    require(type(order) is dict and order.keys() == {"contract", "request", "initial", "handoff",
            "budget", "actions", "cases"} and order["contract"] == "playbook/1", "contract")
    text = order["request"]
    require(type(text) is str and text.strip() and text.isprintable() and len(text) <= 350
            and "<|" not in text and type(order["budget"]) is int and 1 <= order["budget"] <= 40,
            "scope")
    changed = names(order["initial"], 1, 6)
    names(order["handoff"], 1, 4)
    for rows, low, high in ((order["actions"], 1, 16), (order["cases"], 2, 3)):
        require(type(rows) is list and low <= len(rows) <= high
                and all(type(r) is dict and "id" in r for r in rows), "rows")
        names([r["id"] for r in rows], low, high)
    for row in order["actions"]:
        require(row.keys() == {"id", "needs", "adds", "drops", "cost"}
                and type(row["cost"]) is int and 1 <= row["cost"] <= 8, "action")
        needs = names(row["needs"], 0, 4)
        adds, drops = names(row["adds"], 1, 3), names(row["drops"], 0, 2)
        require(drops <= needs and not adds & drops, "effects")
        changed.update(adds | drops)
    for case in order["cases"]:
        require(case.keys() == {"id", "signal", "goal", "avoid"}
                and not names(case["signal"], 0, 3) & changed, "case")
        names(case["goal"], 1, 4)
        names(case["avoid"], 0, 3)
    return order


def slots(order):
    return [PREP] + [c["id"] for c in order["cases"]]


def product(order, proposed):
    return dict(contract="policy/1", order=version(order), prep=proposed[PREP],
                branches={key: proposed[key] for key in slots(order)[1:]})


def instructions(order):
    def words(values):
        return ",".join(values) or "-"

    lines = [order["request"],
             "Submit ONE executable contingency plan for every case. Output action IDs in execution order.",
             "Facts persist unless dropped. Each action requires ALL its needs. Use each ID at most ONCE per path.",
             "First prep (common to ALL, no signal yet) must achieve the handoff. After that ONE case occurs.",
             "Start each branch from the SAME state after prep, add its signal, do only that branch.",
             "At the end of each branch achieve every goal and have NONE of its avoid facts.",
             f'Budget {order["budget"]} per path including prep. Empty list allowed. Omit unnecessary actions.',
             f'Start {words(order["initial"])}. Handoff {words(order["handoff"])}.',
             "Action ID | requires | adds | drops | cost   (- means none)"]
    for a in order["actions"]:
        lines.append(" | ".join((a["id"], words(a["needs"]), words(a["adds"]),
                                  words(a["drops"]), str(a["cost"]))))
    lines.append("Branch | signal | goals | avoid")
    for c in order["cases"]:
        lines.append(" | ".join((c["id"], words(c["signal"]), words(c["goal"]), words(c["avoid"]))))
    return "\n".join(lines)


def schema(order, keys):
    action = dict(type="string", enum=[a["id"] for a in order["actions"]])
    seq = dict(type="array", items=action, maxItems=len(order["actions"]))
    return dict(type="object", properties={k: seq for k in keys}, required=keys, additionalProperties=False)


def valid(order, obj, keys):
    catalog = {a["id"] for a in order["actions"]}
    return type(obj) is dict and obj.keys() == set(keys) and all(
        type(row) is list and len(row) <= len(catalog) and
        all(type(x) is str and x in catalog for x in row) for row in obj.values())


def simulate(order, key, actions, upstream):
    """L1 instrument. Report the first blocker and the reachable prefix, never the inspector's output."""
    by_id = {a["id"]: a for a in order["actions"]}
    if key == PREP:
        facts, prior, cost = set(order["initial"]), [], 0
        wanted, avoid = order["handoff"], []
    else:
        case = next(c for c in order["cases"] if c["id"] == key)
        facts = set(upstream["facts"]).union(case["signal"])
        prior, cost = upstream["used"], upstream["cost"]
        wanted, avoid = case["goal"], case["avoid"]
    used = prior[:]
    problem = {}
    for name in actions:
        spec = by_id[name]
        absent = sorted(set(spec["needs"])-facts)
        if name in used:
            problem = dict(duplicate=name)
        elif absent:
            problem = dict(before=name, missing=absent)
        elif cost+spec["cost"] > order["budget"]:
            problem = dict(over_budget_at=name)
        if problem:
            break
        facts.difference_update(spec["drops"])
        facts.update(spec["adds"])
        used.append(name)
        cost += spec["cost"]
    if not problem:
        missing, forbidden = sorted(set(wanted)-facts), sorted(set(avoid)&facts)
        if missing:
            problem["missing"] = missing
        if forbidden:
            problem["forbidden"] = forbidden
    return dict(facts=sorted(facts), used=used, cost=cost, defect=problem)
