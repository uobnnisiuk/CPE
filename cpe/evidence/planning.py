"""L3. Split a set of decisions between a proposal device and a reader."""
from ..methods import assign, delegate
from .documents import signals
from ..plant import require, version

MODES = ("index", "reader", "adaptive", "revised", "selected")
FEATURES = ("coverage", "margin")
SCOPE = "extractive-evidence/unique/grams-v1/q40/reader-v1"


def route(mode, features, rules, order):
    if mode in ("revised", "selected"):
        require(type(rules) is dict and type(rules.get("rules")) is dict and
                all(key == "*" or (key.startswith(("origin/1/", "origin/2/", "text/1/", "text/2/"))
                                  and len(key.split("/", 2)[2]) == int(key.split("/")[1]))
                    for key in rules["rules"]), "unknown context")
        return delegate(rules, SCOPE, FEATURES, features, signals(order, features), "index", "reader")
    if mode == "adaptive":
        return assign(rules, SCOPE, FEATURES, features, "index", "reader")
    require(mode in MODES and rules is None, "unapproved strategy")
    return [mode]*len(features)


def definition(contract, ranking, mode, rules=None):
    decisions = route(mode, ranking, rules, contract["order"])
    require(len(decisions) == len(contract["order"]["sections"])
            and set(decisions) <= {"reader", "index"}, "incomplete method")
    groups = {k: [f"q{i}" for i, m in enumerate(decisions, 1) if m == k]
              for k in ("index", "reader")}
    steps = {}

    def add(key, op, after, *fields):
        steps[key] = dict(device=op, deps=list(after), fields=list(fields), attempts=1, observe=[])

    if groups["index"]:
        add("extract", "bind", [], groups["index"], ranking)
    if groups["reader"]:
        add("consult", "read", steps, groups["reader"], "$order")
    add("join", "join", steps, "$order")
    add("brief.txt", "render", ["join"], "$order")
    add("evidence.json", "register", ["join"])
    add("qa", "verify", contract["products"])
    return dict(steps=steps, schedule=list(steps), mode=mode, decisions=decisions, ranking=ranking,
                gates=["local", "verify", "properties", "evidence"], policy=version(rules))


design = definition


def validate(plan, contract, ranking, mode, rules, xri):
    require(version(plan) == version(definition(contract, ranking, mode, rules)), "unapproved graph")
    live = set()
    for node in plan["schedule"]:
        step = plan["steps"][node]
        require(set(step["deps"]) <= live and node not in live, "invalid dependency")
        if node != "qa":
            require(xri.choices("L1", step["device"]), "unavailable equipment")
        live.add(node)
    require(plan["schedule"][-1] == "qa" and all(xri.choices("QA", op) for op in ("verify", "properties")),
            "missing QA")
