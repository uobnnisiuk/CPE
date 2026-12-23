"""L3 designs a required subgraph. Validation has its own recipe and gate checks."""
from copy import deepcopy
from graphlib import TopologicalSorter

from ..plant import ATTEMPTS, digest, require, version
from .catalog import FAMILIES
from .intake import resolve

METHODS = {"verify": "source-recomputation-v1", "properties": "predicates-v1"}
GATES = ["local", *METHODS, "evidence"]


def qa_step(contract):
    return dict(device="verify", deps=contract["products"], fields=[], attempts=1)


def recipes_for(family, contract, method):
    # Only the installed family may expand the approved requirements.
    if method != "base":
        require(method in getattr(family, "VARIANTS", {}), "unregistered method")
        return family.VARIANTS[method](deepcopy(contract))
    if hasattr(family, "recipes"):
        return family.recipes(deepcopy(contract))
    return family.RECIPES


def operation(family, name, device, deps, fields):
    return dict(device=device, deps=deps, fields=fields, attempts=ATTEMPTS,
                observe=list(getattr(family, "OBSERVE", {}).get(name, ())))


def graph(contract, method="base"):
    family = FAMILIES[contract["kind"]]
    recipes = recipes_for(family, contract, method)
    steps = {}
    visiting = set()

    def add(name):
        if name in steps:
            return
        require(name not in visiting and name in recipes, "unresolvable dependency")
        visiting.add(name)
        device, deps, fields = recipes[name]
        require(device in family.TOOLS, "out of profile")
        for dep in deps:
            add(dep)
        visiting.remove(name)
        steps[name] = operation(family, name, device, deps, fields)
    for product in contract["products"]:
        add(product)
    steps["qa"] = qa_step(contract)
    return deepcopy(steps)


def validate(contract, steps, objective, calls, choices, method="base"):
    family = FAMILIES[contract["kind"]]
    recipes = recipes_for(family, contract, method)
    require(type(steps) is dict and steps.get("qa") == qa_step(contract), "QA coverage")
    pending = list(contract["products"])
    seen = set()
    while pending:
        node = pending.pop()
        if node in seen:
            continue
        require(node != "qa" and node in recipes and node in steps, "missing stage")
        op, deps, fields = recipes[node]
        expected = operation(family, node, op, deps, fields)
        require(version(steps[node]) == version(expected) and op in family.TOOLS
                and choices("L1", op), "unauthorized stage or unavailable equipment")
        seen.add(node)
        pending.extend(deps)
    require(steps.keys() == seen | {"qa"} and version(steps["qa"]) == version(qa_step(contract))
            and all(choices("QA", op) for op in METHODS), "unapproved work or QA unavailable")
    require(len(seen)*ATTEMPTS + len(METHODS) + calls <= objective["calls"]
            and objective["attempts"] == ATTEMPTS and objective["workers"] == 1, "resource ceiling")
    ranks = {n: steps[n]["deps"] for n in sorted(steps)}
    topo = list(TopologicalSorter(ranks).static_order())
    require(topo[-1] == "qa" and set(topo) == steps.keys(), "invalid graph")
    # Inspection may read an approved ancestor even if its value is no
    # longer an input to the device. Never grant access to a sibling.
    ancestors = {}
    for node in topo[:-1]:
        deps = steps[node]["deps"]
        ancestors[node] = set(deps).union(*(ancestors[p] for p in deps))
        reads = steps[node]["observe"]
        require(len(reads) == len(set(reads)) and set(reads) <= ancestors[node],
                "inspection outside ancestry")
    return topo


def select(contract, files, objective, calls, choices):
    """Rank reviewed methods. A substitution needs its own proven resource fit."""
    family = FAMILIES[contract["kind"]]
    if not hasattr(family, "methods"):
        return "base", None
    sizes = {name: len(data.encode()) for name, data in files.items()}
    order, basis = family.methods(deepcopy(contract), sizes)
    require(len(set(order)) == len(order) and set(order) == {"base", *family.VARIANTS},
            "unapproved methods")
    options = []
    for key in order:
        stages = graph(contract, key)
        reserve = calls + (len(stages)-1)*ATTEMPTS + len(METHODS)
        ops = {s["device"] for n, s in stages.items() if n != "qa"}
        missing = sorted(op for op in ops if not choices("L1", op))
        options.append(dict(method=key, unavailable=missing, max_calls=reserve))
    feasible = [x["method"] for x in options if not x["unavailable"]
                and x["max_calls"] <= objective["calls"]]
    require(feasible and all(choices("QA", op) for op in METHODS), "no eligible plan")
    return feasible[0], dict(policy="qualified/v1", basis=basis, ranked=options, selected=feasible[0])


def definition(ref, steps, topo, hint, inventory, selection=None):
    result = dict(g1=ref, steps=steps, schedule=topo, workers=1, proposal=hint,
                  gates=GATES, inspections=METHODS, equipment=inventory)
    if selection is not None:
        result["selection"] = selection
    return result


def plan(db, xri, request, files, objective, design):
    contract = resolve(request, files)
    requirements = dict(parent=version(objective), request=request, policy="auto",
                        contract=contract, ac=FAMILIES[contract["kind"]].acceptance(contract),
                        inputs=xri.guard.pins.hashes,
                        sources={n: digest(s.encode()) for n, s in files.items()})
    ref = db.put("L3", "g1", requirements)
    hint = xri.propose("L3", "small batch single worker")
    method, selection = select(contract, files, objective, xri.guard.calls, xri.choices)
    steps = (graph(contract, method) if design is graph
             else deepcopy(design(deepcopy(contract))))
    topo = validate(contract, steps, objective, xri.guard.calls, xri.choices, method)
    plan_id = db.put("L3", "g2", definition(ref, steps, topo, hint, xri.bank.inventory(), selection))
    db.send("control", "L3", "L2", "dispatch", plan=plan_id, workers=1)
    return contract, steps, topo
