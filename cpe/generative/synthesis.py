"""Opt-in L3 term proposals, L2 scheduling and L1 compiler dispatch."""
from dataclasses import asdict
import json

from ..plant import Halt, MAX_CALLS, decode, read, require, version
from . import dataflow, plugins, relations
from .equipment import LIMITS, QA, TEST, passes


def prompt(order, fields, feedback):
    api = order["interface"]
    properties = {k: {"type": "string"} for k in fields}
    schema = dict(type="object", properties=properties, required=list(fields), additionalProperties=False)
    text = """Plan a calculation per output. Return JSON mapping each requested field to a nested expression.
Use ONLY these functions. A means any list expression, k an integer or integer parameter.
List operations:
diff(A) adjacent signed changes (next minus previous), prefix(A) running totals including current,
abs(A) absolute values, neg(A) flip signs, unique(A) keep first occurrences in original order,
sort(A), reverse(A), add(A,k), sub(A,k), mul(A,k) elementwise arithmetic.
gt(A,k) keeps items > k; ge >=, lt <, le <=, eq ==, ne !=. Always filter a LIST.
Scalar results: count(A) length, sum(A), min(A), max(A) (empty gives 0);
plus(x,y), minus(x,y) for two scalar results, abs(x) for a scalar.
Nest calls. No Python, infix operators, invented variables, or references to other fields.
Example for list a: total of values below 3 is sum(lt(a,3)); spread is minus(max(a),min(a)).
"""
    text += "List input: " + api["args"][0]
    if len(api["args"]) > 1:
        text += ". Integer input: " + api["args"][1]
    text += "\n" + order["request"] + "\n" + api["spec"]
    text += "\nFields: " + json.dumps({k: api["fields"][k] for k in fields}, ensure_ascii=False)
    text += "\nPublic examples: " + json.dumps(api["tests"], separators=(",", ":"))
    if feedback:
        text += "\n" + feedback
    return dict(format="json", text=text, schema=schema)


def propose(meter, order, fields, feedback):
    raw = meter.complete("L3", "plan", prompt(order, fields, feedback), 220)
    try:
        result = decode(raw.encode())
    except (ValueError, RecursionError) as exc:
        raise Halt("invalid JSON") from exc
    require(type(result) is dict and result.keys() == set(fields), "proposal coverage")
    return result


def approve(meter, order, g1, terms, previous):
    guard = meter.guard
    require(version(order) == version(decode(guard.pins.raw["order"])), "order drift")
    events = (decode(line) for line in read(meter.log.path/"events.jsonl").splitlines())
    latest = [e for e in events if e["event"] == "Inference"][-1]
    row = latest["details"]
    require(latest["to"] == "L3" and row["state"] == "ok" and row["node"] == "plan"
            and row["number"] == meter.totals["calls"]
            and version(decode(row["response"]["text"].encode())) == version(terms),
            "unbound plan")
    plan = dataflow.compile_terms(order["interface"], terms)
    require(guard.calls + len(plan["nodes"]) + 2 <= MAX_CALLS and
            meter.totals["tools"]+2 <= LIMITS["tools"], "graph budget")
    for need, role in ((dataflow.LOWER, "L1"), (TEST, "L1"), (QA, "QA")):
        require(meter.bank.eligible(need, role, 1), "missing equipment")
    return dict(g1=g1, parent=previous, call=meter.totals["calls"], terms=terms,
                equipment=asdict(dataflow.LOWER), compiler=dataflow.DEVICE.identity,
                gates=["assembly", "qa"], acceptance=relations.criteria(guard.pins), **plan)


def execute(meter, graph, ref, api, states):
    db, guard = meter.log, meter.guard
    lines, lineage = {}, {}
    for key in graph["schedule"]:
        node = graph["nodes"][key]
        require(version(graph) == ref and all(d in lines for d in node["deps"]),
                "definition or dependency drift")
        states[key] = "Running"
        device = meter.bank.allocate(guard, dataflow.LOWER, "L1", graph["compiler"])
        statement = device.run(node)
        record = dict(graph=ref, node=key, device=device.identity, call=guard.calls,
                      parents={d: version(lines[d]) for d in node["deps"]}, output=version(statement))
        db.send("observation", "XRI", "L1", "Lowered", **record)
        require(statement == dataflow.lower(node), "compiler mismatch")
        with guard.commit("L1", "accept-"+key):
            lines[key], lineage[key] = statement, record
            states[key] = "Accepted"
    require(version(graph) == ref and graph["nodes"].keys() == lines.keys(), "incomplete plan")
    return dataflow.assemble(api, graph["outputs"], lines), lineage


def run(meter, order, specs, g1, states, first, selection):
    db, api = meter.log, order["interface"]
    dataflow.domain(api)
    meter.bank.items[dataflow.DEVICE.identity] = dataflow.DEVICE
    feedback, revisions = "", []
    while True:
        try:
            terms = propose(meter, order, list(api["fields"]), feedback)
            graph = approve(meter, order, g1, terms, None)
        except Halt as exc:
            if exc.status != "Blocked" or meter.totals["recoveries"]:
                raise
            meter.totals["rejected"] += 1
            db.send("observation", "L3", "L4", "RejectedPlan", reason=str(exc))
            if meter.totals["plan_calls"] != 1:
                raise
            feedback = "Previous design rejected. Correct this problem: " + str(exc)
            continue
        ref = version(graph)
        with meter.guard.commit("L3", "dispatch-"+ref):
            db.send("control", "L3", "L2", "dispatch", plan=ref, definition=graph)
        revisions.append(graph)
        meter.totals["plan_ok"] = True
        module, lineage = execute(meter, graph, ref, api, states)
        first.setdefault(api["name"], module)
        states["assembly"] = "Running"
        functions = list(specs.values())
        result = meter.test("assembly", module, functions)
        ok = passes(result, functions)
        states["assembly"] = "Accepted" if ok else "Rejected"
        g2 = db.put("L3", "g2", dict(g1=g1, route="synthesis", revisions=revisions, active=ref,
                    plugins=plugins.manifest(selection), quality_loop=meter.loop, normalization="bound-v2"))
        if not ok:
            db.send("observation", "L2", "L3", "ReviewGraph", g2=g2, target=version(module))
            require(result["verdict"] == "Fail", "indeterminate assembly")
            raise Halt("plan did not satisfy examples", "Exhausted")
        return module, lineage, g2
