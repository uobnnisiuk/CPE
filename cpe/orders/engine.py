"""Dependency planning (L3), readiness (L2) and bounded tool dispatch (L1/XRI)."""
from graphlib import TopologicalSorter
from pathlib import Path
import subprocess
import sys
import time

from ..equipment import XRI
from ..plant import (ATTEMPTS, Halt, decode, digest, encode, require, version)
from .catalog import FAMILIES
from .intake import resolve

INSPECTOR = Path(__file__).with_name("inspector.py")


def independent(envelope):
    proc = subprocess.run([sys.executable, "-I", "-B", str(INSPECTOR)],
                          input=encode(envelope), capture_output=True,
                          check=True, timeout=5, env={})
    return decode(proc.stdout)


# Only these pure equipment operations are selectable. Never import from inputs.
TOOLS = {"verify": ("QA", independent)}
for family in FAMILIES.values():
    for name, fn in family.TOOLS.items():
        if name in TOOLS and TOOLS[name] != ("L1", fn):
            raise ValueError("device collision: " + name)
        TOOLS[name] = ("L1", fn)


class OrderXRI(XRI):
    def perform(self, role, op, node, *args):
        require(op in TOOLS and role == TOOLS[op][0], "equipment permission")
        self.guard.charge(role, op)
        started = time.monotonic_ns()
        info = dict(node=node, device=op + "-v1", call=self.guard.calls,
                    input=version(args), state="error")
        try:
            value = TOOLS[op][1](*args)
            info.update(output=version(value), state="ok")
            return value
        finally:
            self.guard.db.send("observation", "XRI", role, op,
                               elapsed_ns=time.monotonic_ns()-started, **info)


def graph(contract):
    family = FAMILIES[contract["kind"]]
    steps = {}
    visiting = set()

    def add(name):
        if name in steps:
            return
        require(name not in visiting and name in family.RECIPES, "unresolvable dependency")
        visiting.add(name)
        device, deps, fields = family.RECIPES[name]
        require(device in family.TOOLS, "out of profile")
        require(TOOLS[device][0] == "L1", "invalid role")
        for dep in deps:
            add(dep)
        visiting.remove(name)
        steps[name] = dict(device=device, deps=deps, fields=fields, attempts=ATTEMPTS)
    for product in contract["products"]:
        add(product)
    steps["qa"] = dict(device="verify", deps=contract["products"], fields=[], attempts=1)
    return steps


def plan(db, xri, request, files, objective):
    contract = resolve(request, files)
    requirements = dict(parent=version(objective), request=request, policy="auto",
                        contract=contract, ac=FAMILIES[contract["kind"]].acceptance(contract), inputs=xri.guard.pins.hashes,
                        sources={n: digest(s.encode()) for n, s in files.items()})
    ref = db.put("L3", "g1", requirements)
    hint = xri.propose("L3", "small batch single worker")
    steps = graph(contract)
    require(sum(s["attempts"] for s in steps.values()) + xri.guard.calls <= objective["calls"],
            "resource ceiling")
    require(steps["qa"]["deps"] == contract["products"] and
            all(p in steps for p in contract["products"]), "QA coverage")
    topo = list(TopologicalSorter({n: s["deps"] for n, s in steps.items()}).static_order())
    require(topo[-1] == "qa" and set(topo) == steps.keys(), "invalid graph")
    plan_id = db.put("L3", "g2", dict(g1=ref, steps=steps, schedule=topo,
                                      workers=1, proposal=hint, gates=["local", "qa", "evidence"]))
    db.send("control", "L3", "L2", "dispatch", plan=plan_id, workers=1)
    return contract, steps, topo


def arguments(step, files, contract, values):
    args = [values[parent] for parent in step["deps"]]
    for field in step["fields"]:
        if isinstance(field, str) and field.startswith("@"):
            args.append(files[contract[field[1:]]])
        elif isinstance(field, str) and field.startswith("$"):
            args.append(contract[field[1:]])
        else:
            args.append(field)
    return args


def execute(db, xri, node, step, files, contract, values, stats):
    args = arguments(step, files, contract, values)
    tool = step["device"]
    for attempt in range(1, step["attempts"] + 1):
        stats["attempts"] += 1
        try:
            result = xri.perform("L1", tool, node, *args)
        except TimeoutError:
            if attempt == step["attempts"]:
                raise Halt("equipment unavailable " + node)
            stats["recoveries"] += 1
            db.send("control", "L1", "L1", "Recovery", node=node, attempt=attempt)
            continue
        except ValueError as exc:
            raise Halt("invalid source at " + node + ": " + str(exc)[:120]) from exc
        db.send("data", "L0", "L1", "Generated", node=node, target=version(result))
        FAMILIES[contract["kind"]].local(node, result, values)
        with xri.guard.commit("L1", "accept-" + node):
            db.send("observation", "L1", "L2", "StageAccepted", node=node, target=version(result))
        return result


def supervise(db, xri, files, contract, steps, topo, stats, states):
    values, lineage = {}, {}
    for node in topo:
        step = steps[node]
        parents = step["deps"]
        require(all(states.get(dep) == "Accepted" for dep in parents), "predecessor")
        if node == "qa":
            break
        states[node] = "Running"
        pins = {p: version(values[p]) for p in parents}
        db.send("control", "L2", "L1", "work", node=node, parents=pins,
                allowed=step["device"], limit=step["attempts"])
        result = execute(db, xri, node, step, files, contract, values, stats)
        require(all(version(values[p]) == h for p, h in pins.items()), "changed dependency")
        lineage[node] = dict(output=version(result), parents=pins, operation=step["device"])
        values[node] = result
        states[node] = "Accepted"
    products = {k: values[k] for k in contract["products"]}
    artifacts = {k: digest(v.encode()) for k, v in products.items()}
    require(sum(len(v.encode()) for v in products.values()) <= 500_000, "product size")
    with xri.guard.commit("L1", "integrate"):
        db.put("L1", "g3", dict(g2=db.objects["g2"], lineage=lineage, artifacts=artifacts))
    db.send("observation", "L2", "L3", "Produced", target=version(artifacts))
    states["qa"] = "Running"
    db.send("control", "L2", "QA", "inspect", target=version(artifacts))
    return products
