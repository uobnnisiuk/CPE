"""L2 readiness, work delegation, commit and escalation. No recipe expansion."""
from collections import Counter
from copy import deepcopy

from ..plant import digest, require, version
from .catalog import FAMILIES
from .harness import Work, arguments, execute


def supervise(db, xri, files, contract, steps, topo, stats, states, choose_ready, agent, *, family=None):
    values, lineage = {}, {}
    # Count users, not reads or attempts. QA keeps the final products live.
    readers = {n: set(s["deps"]).union(s.get("observe", ())) for n, s in steps.items()}
    remaining = Counter(parent for sources in readers.values() for parent in sources)
    if family is None:
        family = FAMILIES[contract["kind"]]
    while True:
        ready = tuple(n for n in topo if n not in states and
                      all(states.get(p) == "Accepted" for p in steps[n]["deps"]))
        require(ready, "stalled graph")
        node = choose_ready(ready)
        require(type(node) is str and node in ready, "predecessor")
        if node == "qa":
            require(len(lineage) == len(steps)-1 and set(values) == set(contract["products"]),
                    "premature QA")
            break
        step = steps[node]
        states[node] = "Running"
        bound = {p: version(values[p]) for p in readers[node]}
        require(all(bound[p] == lineage[p]["output"] for p in bound), "stale parent")
        pins = {p: bound[p] for p in step["deps"]}
        observed = {p: bound[p] for p in step["observe"]}
        args = arguments(step, files, contract, values)
        work = Work(node, step["device"], version(args), step["attempts"])
        db.send("control", "L2", "L1", "work", node=node, parents=pins, input=work.inputs,
                allowed=work.operation, limit=work.limit, observed=observed)

        def evaluate(candidate):
            context = {p: deepcopy(values[p]) for p in observed}
            family.local(node, candidate, context)

        result, device, call = execute(db, xri, work, args, evaluate, agent, stats)
        require(all(version(values[p]) == h for p, h in bound.items()), "changed dependency")
        lineage[node] = dict(output=version(result), parents=pins, observed=observed,
                             operation=work.operation, device=device, call=call, input=work.inputs)
        values[node] = result
        states[node] = "Accepted"
        del args, result
        retired = {}
        for parent in readers[node]:
            remaining[parent] -= 1
            if remaining[parent] == 0:
                retired[parent] = bound[parent]
                del values[parent]
        if retired:
            db.send("observation", "L2", "DB", "last-use", node=node, released=retired)
    products = {k: values[k] for k in contract["products"]}
    require(all(type(v) is str for v in products.values()), "unstructured product")
    artifacts = {k: digest(v.encode()) for k, v in products.items()}
    require(sum(len(v.encode()) for v in products.values()) <= 500_000, "product size")
    with xri.guard.commit("L1", "integrate"):
        db.put("L1", "g3", dict(g2=db.objects["g2"], lineage=lineage, artifacts=artifacts))
    db.send("observation", "L2", "L3", "Produced", target=version(artifacts))
    states["qa"] = "Running"
    db.send("control", "L2", "QA", "inspect", target=version(artifacts))
    return products
