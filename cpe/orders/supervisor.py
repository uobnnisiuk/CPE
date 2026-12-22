"""L2 readiness, work delegation, commit and escalation. No recipe expansion."""
from copy import deepcopy

from ..plant import digest, require, version
from .catalog import FAMILIES
from .harness import Work, arguments, execute


def supervise(db, xri, files, contract, steps, topo, stats, states, choose_ready, agent):
    values, lineage = {}, {}
    family = FAMILIES[contract["kind"]]
    while True:
        ready = tuple(n for n in topo if n not in states and
                      all(states.get(p) == "Accepted" for p in steps[n]["deps"]))
        require(ready, "stalled graph")
        node = choose_ready(ready)
        require(type(node) is str and node in ready, "predecessor")
        if node == "qa":
            require(len(values) == len(steps)-1, "premature QA")
            break
        step = steps[node]
        states[node] = "Running"
        pins = {p: version(values[p]) for p in step["deps"]}
        args = arguments(step, files, contract, values)
        work = Work(node, step["device"], version(args), step["attempts"])
        db.send("control", "L2", "L1", "work", node=node, parents=pins, input=work.inputs,
                allowed=work.operation, limit=work.limit)
        result, device, call = execute(db, xri, work, args,
                                      lambda r: family.local(node, r, deepcopy(values)),
                                      agent, stats)
        require(all(version(values[p]) == h for p, h in pins.items()), "changed dependency")
        lineage[node] = dict(output=version(result), parents=pins, operation=work.operation,
                             device=device, call=call, input=work.inputs)
        values[node] = result
        states[node] = "Accepted"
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
