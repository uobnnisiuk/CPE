"""Read-only policy acceptance by replay from the original order. No planner imports."""
from hashlib import sha256
import json
import re


class _Invalid(ValueError):
    pass


def _require(condition, reason):
    if not condition:
        raise _Invalid(reason)


def _record(value, keys):
    _require(type(value) is dict and len(value) == len(keys)
             and all(type(k) is str and len(k) <= 18 for k in value)
             and value.keys() == keys, "record fields")


def _array(value, low, high):
    _require(type(value) is list and low <= len(value) <= high, "array bounds")


def _name(value):
    _require(type(value) is str and 1 <= len(value) <= 18 and value != "prep"
             and re.fullmatch(r"[a-z][a-z0-9_]*", value), "identifier")


def _names(value, low, high):
    _array(value, low, high)
    for name in value:
        _name(name)
    _require(len(value) == len(set(value)), "duplicate identifier")


def _validate(order, product):
    _record(order, {"contract", "request", "initial", "handoff", "budget", "actions", "cases"})
    _require(type(order["contract"]) is str and order["contract"] == "playbook/1", "order contract")
    text = order["request"]
    _require(type(text) is str and 1 <= len(text) <= 350 and text.isprintable()
             and text.strip() and "<|" not in text, "request")
    _require(type(order["budget"]) is int and 1 <= order["budget"] <= 40, "budget")
    _names(order["initial"], 1, 6)
    _names(order["handoff"], 1, 4)
    _array(order["actions"], 1, 16)
    actions = {}
    effects = set(order["initial"])
    for item in order["actions"]:
        _record(item, {"id", "needs", "adds", "drops", "cost"})
        _name(item["id"])
        _require(item["id"] not in actions, "duplicate action")
        _require(type(item["cost"]) is int and 1 <= item["cost"] <= 8, "cost")
        _names(item["needs"], 0, 4)
        _names(item["adds"], 1, 3)
        _names(item["drops"], 0, 2)
        _require(set(item["drops"]) <= set(item["needs"])
                 and set(item["adds"]).isdisjoint(item["drops"]), "invalid effects")
        effects.update(item["adds"], item["drops"])
        actions[item["id"]] = item
    _array(order["cases"], 2, 3)
    cases = set()
    for branch in order["cases"]:
        _record(branch, {"id", "signal", "goal", "avoid"})
        _name(branch["id"])
        _require(branch["id"] not in cases, "duplicate case")
        cases.add(branch["id"])
        _names(branch["signal"], 0, 3)
        _names(branch["goal"], 1, 4)
        _names(branch["avoid"], 0, 3)
        _require(effects.isdisjoint(branch["signal"]), "signal is not external")

    _record(product, {"contract", "order", "prep", "branches"})
    _require(type(product["contract"]) is str and product["contract"] == "policy/1", "policy contract")
    canonical = (json.dumps(order, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    _require(type(product["order"]) is str and product["order"] == sha256(canonical).hexdigest(),
             "order version")
    _names(product["prep"], 0, len(actions))
    _record(product["branches"], cases)
    for steps in product["branches"].values():
        _names(steps, 0, len(actions))
    return actions


def inspect(order: dict, product: dict) -> dict:
    """Run the shared prefix once, then fork independent paths at the observation."""
    checked = 0
    errors = []
    try:
        actions = _validate(order, product)

        def advance(facts, used, cost, steps):
            for name in steps:
                _require(name in actions, "unknown action "+name)
                _require(name not in used, "repeated action "+name)
                task = actions[name]
                _require(facts.issuperset(task["needs"]), "missing prerequisite for "+name)
                cost += task["cost"]
                _require(cost <= order["budget"], "budget exceeded at "+name)
                facts.difference_update(task["drops"])
                facts.update(task["adds"])
                used.add(name)
            return cost

        common, used = set(order["initial"]), set()
        spent = advance(common, used, 0, product["prep"])
        _require(common.issuperset(order["handoff"]), "incomplete handoff")
        for case in order["cases"]:
            checked += 1
            key = case["id"]
            facts = common.union(case["signal"])
            try:
                advance(facts, used.copy(), spent, product["branches"][key])
                _require(facts.issuperset(case["goal"]), "missing goal")
                _require(facts.isdisjoint(case["avoid"]), "forbidden final fact")
            except _Invalid as exc:
                errors.append(key+": "+str(exc))
    except _Invalid as exc:
        errors.append(str(exc))
    return dict(verdict="Fail" if errors else "Pass", checked=checked, errors=errors)
