"""Derive extra public checks under a separately approved composition law."""
from copy import deepcopy

from ..plant import Halt, decode, encode, require, version
from . import dataflow, planning


def expand(order, policy):
    """Return a new interface order, retaining every original check.

    The installer warrants that repeating the chosen list with a separator
    stays in domain and that each field obeys its stated law. Public examples
    can contradict this claim, but cannot prove it. Never infer a law from them.
    """
    try:
        require(type(order) is dict and "interface" in order, "relation scope")
        planning.intake(order, order["request"])
        api = order["interface"]
        require(type(policy) is dict and set(policy) == {"arg", "ops"} and
                policy["arg"] in api["args"] and type(policy["ops"]) is list and
                len(policy["ops"]) == 1 and len(encode(policy)) < 6400 and
                decode(encode(policy)) == policy, "relation policy")
        index = api["args"].index(policy["arg"])
        op = policy["ops"][0]
        require(type(op) is dict and set(op) == {"op", "separator", "fields"} and
                op["op"] == "repeat" and type(op["fields"]) is dict and
                op["fields"].keys() == api["fields"].keys() and
                all(v in ("sum", "max") for v in op["fields"].values()), "relation fields")

        result = deepcopy(order)
        cases = result["interface"]["tests"]
        seen = {}

        def register(test):
            key, expected = version(test["args"]), version(test["expected"])
            if key in seen:
                require(seen[key] == expected, "contradictory public checks")
                return False
            seen[key] = expected
            return True

        for case in cases:
            register(case)
        for case in api["tests"]:
            args = deepcopy(case["args"])
            items = args[index]
            require(type(items) is list and all(type(v) is int for v in case["expected"].values()),
                    "repeat requires a list and integer fields")
            args[index] = items + [deepcopy(op["separator"])] + deepcopy(items)
            values = {k: v + v if op["fields"][k] == "sum" else v
                      for k, v in case["expected"].items()}
            derived = dict(args=args, expected=values)
            if register(derived):
                cases.append(derived)
        require(len(cases) > len(api["tests"]), "no additional checks")
        planning.intake(result, order["request"])
        return result
    except (KeyError, TypeError, ValueError, RecursionError) as exc:
        raise Halt("invalid relation input") from exc


def supplement(order, rows):
    """Additional installer-owned, disjoint observations. Not a planning input."""
    planning.intake(order, order["request"])
    api = order.get("interface")
    require(api and len(api["args"]) == 1 and len(api["tests"]) == 5
            and type(rows) is list and len(rows) == 12, "qualification scope")
    for row in rows:
        require(type(row) is dict and row.keys() == {"args", "expected"}
                and type(row["args"]) is list and len(row["args"]) == 1
                and type(row["expected"]) is dict and row["expected"].keys() == api["fields"].keys()
                and all(type(n) is int and abs(n) <= 10**12 for n in row["expected"].values()),
                "qualification coverage")
    functions = planning.external_functions(order)
    functions[0]["tests"].extend(deepcopy(rows))
    tests = functions[0]["tests"]
    require(len({version(t["args"]) for t in tests}) == len(tests), "overlapping checks")
    dataflow.domain(dict(api, tests=tests))
    return functions


def inspection(pins):
    """Rebuild the independent check set from the pinned external inputs."""
    order = decode(pins.raw["order"])
    if "assurance" in pins.raw:
        record = decode(pins.raw["assurance"])
        require(type(record) is dict and set(record) == {"contract", "attachment", "policy"}
                and record["contract"] in ("relations/1", "examples/1")
                and record["attachment"] == pins.hashes["order"], "unbound QA contract")
        if record["contract"] == "examples/1":
            return supplement(order, record["policy"])
        order = expand(order, record["policy"])
    return planning.external_functions(order)


def criteria(pins):
    terms = planning.acceptance(decode(pins.raw["order"]))
    if "assurance" in pins.raw:
        checks = inspection(pins)
        terms.append(dict(contract=decode(pins.raw["assurance"])["contract"],
                          approval=pins.hashes["assurance"],
                          checks=version(checks), count=len(checks[0]["tests"])))
    return terms


def bind(plan, pins):
    if "assurance" not in pins.raw:
        return plan
    # The accepted plan cannot select, omit or change the additional gate.
    steps = plan["steps"]
    qa = dict(steps["qa"], inspection=criteria(pins)[-1])
    return dict(plan, steps=dict(steps, qa=qa))
