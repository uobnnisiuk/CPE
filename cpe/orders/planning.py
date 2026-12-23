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


def recipes_for(family, contract):
    # Only the installed family may expand the approved requirements.
    if hasattr(family, "recipes"):
        return family.recipes(deepcopy(contract))
    return family.RECIPES


def graph(contract):
    family = FAMILIES[contract["kind"]]
    recipes = recipes_for(family, contract)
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
        steps[name] = dict(device=device, deps=deps, fields=fields, attempts=ATTEMPTS)
    for product in contract["products"]:
        add(product)
    steps["qa"] = qa_step(contract)
    return deepcopy(steps)


def validate(contract, steps, objective, calls, choices):
    family = FAMILIES[contract["kind"]]
    recipes = recipes_for(family, contract)
    require(type(steps) is dict and steps.get("qa") == qa_step(contract), "QA coverage")
    pending = list(contract["products"])
    seen = set()
    while pending:
        node = pending.pop()
        if node in seen:
            continue
        require(node != "qa" and node in recipes and node in steps, "missing stage")
        op, deps, fields = recipes[node]
        expected = dict(device=op, deps=deps, fields=fields, attempts=ATTEMPTS)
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
    return topo


def definition(ref, steps, topo, hint, inventory):
    return dict(g1=ref, steps=steps, schedule=topo, workers=1, proposal=hint,
                gates=GATES, inspections=METHODS, equipment=inventory)


def plan(db, xri, request, files, objective, design):
    contract = resolve(request, files)
    requirements = dict(parent=version(objective), request=request, policy="auto",
                        contract=contract, ac=FAMILIES[contract["kind"]].acceptance(contract),
                        inputs=xri.guard.pins.hashes,
                        sources={n: digest(s.encode()) for n, s in files.items()})
    ref = db.put("L3", "g1", requirements)
    hint = xri.propose("L3", "small batch single worker")
    steps = deepcopy(design(deepcopy(contract)))
    topo = validate(contract, steps, objective, xri.guard.calls, xri.choices)
    plan_id = db.put("L3", "g2", definition(ref, steps, topo, hint, xri.bank.inventory()))
    db.send("control", "L3", "L2", "dispatch", plan=plan_id, workers=1)
    return contract, steps, topo
