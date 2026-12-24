"""A final localized operator edit for failed paths with shared consumption."""
import json

from ..plant import require
from ..resources import Device, Need
from . import intent, problem as p


PROBE = Need("locate-contention", "relations", "shortage/1", "diagnostic", "production")


def inspect(order, prior):
    hints = intent.board(order)
    index = {a["id"]: a for a in order["actions"]}
    alerts = {}
    for slot, goals, _, signal in intent.phases(order):
        if prior["states"][slot] != "Rejected":
            continue
        start = (order["initial"] if slot == p.PREP else prior["observations"][p.PREP]["facts"])
        available = set(start).union(signal)
        items = [index[k] for k in prior["proposed"][slot]]
        conflicts = []
        for fact in sorted({f for item in items for f in item["drops"]}):
            users = [a["id"] for a in items if fact in a["needs"]]
            drops = [a["id"] for a in items if fact in a["drops"]]
            supply = int(fact in available) + sum(fact in a["adds"] for a in items)
            restore = [k for k in hints["menus"][slot]
                       if k not in prior["proposed"][slot] and fact in index[k]["adds"]]
            demand = len(drops)+int(fact in goals)
            if demand > supply or (restore and len(users) > 1):
                conflicts.append(dict(fact=fact, consumers=drops, users=users,
                                      supply_bound=supply, demand=demand, replenishment=restore))
        if conflicts:
            alerts[slot] = dict(conflicts=conflicts, start=sorted(available))
    return dict(board=hints, alerts=alerts)


def edits(prior, report):
    fields = {}
    for slot, row in report["alerts"].items():
        removes = {k for c in row["conflicts"] for k in c["consumers"]}
        adds = {k for c in row["conflicts"] for k in c["replenishment"]}
        fields[slot] = ["remove_"+k for k in sorted(removes) if k in prior["proposed"][slot]]
        fields[slot] += ["add_"+k for k in sorted(adds)]
    return fields


def context(order, prior, report):
    ops = {a["id"]: a for a in order["actions"]}
    fields = edits(prior, report)
    lines = [order["request"], "Repair one resource conflict per marked phase.",
             "Keep sources of needed facts. If two operations use up the same fact, keep the one"
             " whose output is needed and remove a redundant consumer. Add a supplier to replenish a spent fact.",
             "The tool reorders all remaining operations. No other changes.",
             f'Total budget per path {order["budget"]}.']
    for slot, goals, avoid, _ in intent.phases(order):
        if slot not in fields:
            continue
        lines += [f"{slot} must get {','.join(goals)}; avoid {','.join(avoid) or 'none'}.",
                  json.dumps(report["alerts"][slot], separators=(",", ":"))]
        names = prior["proposed"][slot]+[e[4:] for e in fields[slot] if e.startswith("add_")]
        for name in names:
            a = ops[name]
            lines.append(f"{name}: needs {','.join(a['needs'])}, gives {','.join(a['adds'])}, "
                         f"consumes {','.join(a['drops']) or 'none'}, cost {a['cost']}.")
        lines.append("Choose one: "+" or ".join(fields[slot]))
    schema = dict(type="object", required=list(fields), additionalProperties=False,
                  properties={k: dict(type="string", enum=v) for k, v in fields.items()})
    return dict(format="json", text="\n".join(lines), schema=schema)


def apply(prior, report, choice):
    allowed = edits(prior, report)
    require(type(choice) is dict and choice.keys() == allowed.keys() and choice, "edit scope")
    selected = {k: list(v) for k, v in prior["proposed"].items()}
    for k, edit in choice.items():
        require(type(edit) is str and edit in allowed[k] and prior["states"][k] == "Rejected",
                "edit not authorized")
        operation, name = edit.split("_", 1)
        if operation == "add":
            selected[k].append(name)
        else:
            selected[k].remove(name)
    return selected


DEVICE = Device("resource-conflict/1", PROBE, frozenset({"L3"}), inspect)
