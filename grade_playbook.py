"""Offline acceptance of a policy against a separately trusted playbook.

No production imports, planner or trace. Facts and consumed actions occupy
separate bit vectors. Only the end of each path is tested for forbidden facts.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys


def _require(ok):
    if not ok:
        raise ValueError("invalid order or policy")


def _name(value):
    return type(value) is str and value != "prep" and re.fullmatch("[a-z][a-z0-9_]{0,17}", value)


def _sequence(value, low, high):
    _require(type(value) is list and low <= len(value) <= high)
    return value


def _program(order):
    _require(type(order) is dict and order.keys() == {
        "contract", "request", "initial", "handoff", "budget", "actions", "cases"
    } and order["contract"] == "playbook/1")
    text, budget = order["request"], order["budget"]
    _require(type(text) is str and text.strip() and len(text) <= 350 and text.isprintable() and "<|" not in text
             and type(budget) is int and 1 <= budget <= 40)
    bits = {}

    def mask(names, low, high):
        result = 0
        for name in _sequence(names, low, high):
            _require(_name(name))
            bit = bits.setdefault(name, 1 << len(bits))
            _require(not result & bit)
            result |= bit
        return result

    start = mask(order["initial"], 1, 6)
    handoff = mask(order["handoff"], 1, 4)
    reserved = start
    actions = {}
    for row in _sequence(order["actions"], 1, 16):
        _require(type(row) is dict and row.keys() == {"id", "needs", "adds", "drops", "cost"})
        name, cost = row["id"], row["cost"]
        _require(_name(name) and name not in actions and type(cost) is int and 1 <= cost <= 8)
        needs = mask(row["needs"], 0, 4)
        adds = mask(row["adds"], 1, 3)
        drops = mask(row["drops"], 0, 2)
        _require((drops & needs) == drops and (drops & adds) == 0)
        reserved |= adds | drops
        actions[name] = (needs, adds, drops, cost, 1 << len(actions))
    cases = {}
    for row in _sequence(order["cases"], 2, 3):
        _require(type(row) is dict and row.keys() == {"id", "signal", "goal", "avoid"})
        name = row["id"]
        signal = mask(row["signal"], 0, 3)
        _require(_name(name) and name not in cases and not signal & reserved)
        cases[name] = (signal, mask(row["goal"], 1, 4), mask(row["avoid"], 0, 3))
    return actions, cases, start, handoff, budget


def pin(order):
    canonical = json.dumps(order, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
    return sha256((canonical + "\n").encode()).hexdigest()


def evaluate(order: dict, product: dict) -> bool:
    """A single failed path, malformed object or stale binding rejects the whole policy."""
    try:
        actions, cases, initial, handoff, budget = _program(order)
        _require(type(product) is dict and product.keys() == {"contract", "order", "prep", "branches"}
                 and product["contract"] == "policy/1" and product["order"] == pin(order))
        branches = product["branches"]
        _require(type(branches) is dict and branches.keys() == cases.keys())

        def play(word, state, used, credit):
            for name in _sequence(word, 0, len(actions)):
                _require(_name(name) and name in actions)
                needs, adds, drops, cost, token = actions[name]
                _require((used & token) == 0 and (state & needs) == needs and credit >= cost)
                state = (state & ~drops) | adds
                used |= token
                credit -= cost
            return state, used, credit

        ready, consumed, balance = play(product["prep"], initial, 0, budget)
        _require((ready & handoff) == handoff)
        for name, (signal, goal, forbidden) in cases.items():
            final, _, _ = play(branches[name], ready | signal, consumed, balance)
            _require((final & goal) == goal and (final & forbidden) == 0)
        return True
    except (ValueError, TypeError, LookupError, ArithmeticError, RecursionError):
        return False


def _load(path):
    def unique(pairs):
        obj = dict(pairs)
        _require(len(obj) == len(pairs))
        return obj

    _require(path.is_file() and not path.is_symlink())
    with path.open("rb") as stream:
        raw = stream.read(2_000_001)
    _require(len(raw) <= 2_000_000)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=lambda _: _require(False))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python3 -I -B grade_playbook.py ORDER.json POLICY.json")
    try:
        passed = evaluate(_load(Path(sys.argv[1])), _load(Path(sys.argv[2])))
    except (ValueError, OSError, RecursionError):
        passed = False
    print(json.dumps({"accepted": passed}))
    sys.exit(0 if passed else 1)
