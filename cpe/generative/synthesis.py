"""Opt-in L3 term proposals, L2 scheduling and L1 compiler dispatch."""
from dataclasses import asdict
import json

from ..plant import Halt, MAX_CALLS, decode, read, require, version
from . import dataflow, hypotheses, plugins, relations, transfer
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


def propose(meter, message, fields):
    raw = meter.complete("L3", "plan", message, 220)
    try:
        result = decode(raw.encode())
    except (ValueError, RecursionError) as exc:
        raise Halt("invalid JSON") from exc
    require(type(result) is dict and result.keys() == set(fields), "proposal coverage")
    return result


def approve(meter, order, g1, reply, previous, options, locked, assets=None, combine=False):
    guard = meter.guard
    require(version(order) == version(decode(guard.pins.raw["order"])), "order drift")
    if assets is not None:
        require(previous is None and options is not None, "mixed transfer")
        transfer.check(order["interface"], guard.pins, assets, locked, combine)
    if assets is not None and not options["options"]:
        require(not reply and meter.totals["calls"] == 0, "unexpected inference")
    else:
        events = (decode(line) for line in read(meter.log.path/"events.jsonl").splitlines())
        latest = [e for e in events if e["event"] == "Inference"][-1]
        row = latest["details"]
        require(latest["to"] == "L3" and row["state"] == "ok" and row["node"] == "plan"
                and row["number"] == meter.totals["calls"]
                and version(decode(row["response"]["text"].encode())) == version(reply),
                "unbound plan")
    if options is None:
        require(not locked and not previous, "unexpected history")
        terms = reply
    else:
        require(not locked.keys() & options["options"].keys(), "protected output")
        terms = dict(locked, **hypotheses.choose(options, reply))
    if assets is not None:
        transfer.exclusions(order["interface"], guard.pins, terms)
    plan = dataflow.compile_terms(order["interface"], terms)
    require(guard.calls + len(plan["nodes"]) + 2 <= MAX_CALLS and
            meter.totals["tools"]+2 <= LIMITS["tools"], "graph budget")
    for need, role in ((dataflow.LOWER, "L1"), (TEST, "L1"), (QA, "QA")):
        require(meter.bank.eligible(need, role, 1), "missing equipment")
    return dict(**({"assets": assets} if assets is not None else {}),
                g1=g1, parent=previous, call=meter.totals["calls"], terms=terms,
                equipment=asdict(dataflow.LOWER), compiler=dataflow.DEVICE.identity,
                gates=["assembly", "qa"], acceptance=relations.criteria(guard.pins), **plan)


def execute(meter, graph, ref, api, states, cache):
    db, guard = meter.log, meter.guard
    lines, lineage = {}, {}
    for key in graph["schedule"]:
        node = graph["nodes"][key]
        require(version(graph) == ref and all(d in lines for d in node["deps"]),
                "definition or dependency drift")
        if key in cache:
            old_node, statement, record = cache[key]
            require(states[key] == "Accepted" and node == old_node and
                    record["graph"] == graph["parent"] and record["device"] == graph["compiler"]
                    and record["output"] == version(statement) and
                    record["parents"] == {d: version(lines[d]) for d in node["deps"]},
                    "stale intermediate")
            with guard.commit("L2", "reuse-"+key):
                lines[key] = statement
                lineage[key] = dict(record, reused_by=ref)
                meter.totals["reused"] += 1
                db.send("observation", "L2", "L3", "Reused", **lineage[key])
            continue
        states[key] = "Running"
        device = meter.bank.allocate(guard, dataflow.LOWER, "L1", graph["compiler"])
        statement = device.run(node)
        record = dict(graph=ref, node=key, device=device.identity, call=guard.calls,
                      parents={d: version(lines[d]) for d in node["deps"]}, output=version(statement))
        db.send("observation", "XRI", "L1", "Lowered", **record)
        require(statement == dataflow.lower(node), "compiler mismatch")
        with guard.commit("L1", "accept-"+key):
            cache[key] = (node, statement, record)
            lines[key], lineage[key] = statement, record
            states[key] = "Accepted"
    require(version(graph) == ref and graph["nodes"].keys() == lines.keys(), "incomplete plan")
    return dataflow.assemble(api, graph["outputs"], lines), lineage


def diagnose(api, result):
    """L2 may propose replacing only outputs with complete, negative observations."""
    rows = result.get("cells", [])
    expected = {(i, k) for i in range(1, len(api["tests"])+1) for k in api["fields"]}
    require(result["checked"] == len(api["tests"]) and len(rows) == len(expected)
            and all(type(r["case"]) is int and type(r["pass"]) is bool for r in rows)
            and {(r["case"], r["key"]) for r in rows} == expected, "incomplete observations")
    failed = sorted({r["key"] for r in rows if not r["pass"]})
    require(failed, "unlocalized failure")
    return failed


def alternatives(meter, api, fields, reply):
    hints = {k: v for k, v in reply.items() if type(v) is str and len(v) <= 320}
    device = meter.bank.allocate(meter.guard, hypotheses.SEARCH, "L3")
    options = device.run(api, fields, hints)
    meter.log.send("observation", "XRI", "L3", "Alternatives", call=meter.guard.calls,
                   node="search", device=device.identity, hints=version(hints), **options)
    meter.guard.check()
    return options


def invalidate(meter, old, graph, states):
    """Only an accepted replacement can retire parts of the current instance."""
    require(graph["parent"] == version(old) and old["g1"] == graph["g1"] and
            old["compiler"] == graph["compiler"], "stale replacement")
    retired = sorted(old["nodes"].keys() - graph["nodes"].keys())
    require(old["outputs"] != graph["outputs"], "no changed output")
    with meter.guard.commit("L2", "invalidate"):
        for key in retired:
            states[key] = "Invalidated"
        meter.log.send("control", "L2", "L1", "Invalidated", previous=version(old),
                       successor=version(graph), nodes=retired, assembly=True)


def run(meter, order, specs, g1, states, first, selection):
    db, api = meter.log, order["interface"]
    dataflow.domain(api)
    adapt = selection.harness == "replan"
    meter.bank.items[dataflow.DEVICE.identity] = dataflow.DEVICE
    reuse = selection.harness in plugins.TRANSFER
    menu = selection.harness == "menu" or reuse
    if adapt or menu:
        meter.bank.items[hypotheses.DEVICE.identity] = hypotheses.DEVICE
    revisions, cache, locked = [], {}, {}
    fields = list(api["fields"])
    options, previous = None, None
    combine = selection.harness == "compose"
    assets = None
    if reuse:
        assets = transfer.inspect(meter, api, True) if combine else transfer.inspect(meter, api)
        locked = {k: v["term"] for k, v in assets["selected"].items()}
        fields = [k for k in fields if k not in locked]
    if menu and not fields:
        options, message = {"options": {}}, None
    elif menu:
        options = alternatives(meter, api, fields, {})
        message = hypotheses.decision(order, options, "none, initial design")
    else:
        message = prompt(order, fields, "")
    while True:
        reply = {}
        try:
            if fields:
                reply = propose(meter, message, fields)
            graph = approve(meter, order, g1, reply, previous, options, locked, assets, combine)
        except Halt as exc:
            if exc.status != "Blocked" or meter.totals["recoveries"]:
                raise
            db.send("observation", "L3", "L4", "RejectedPlan", reason=str(exc))
            meter.totals["rejected"] += 1
            if menu or meter.totals["plan_calls"] != 1:
                raise
            if adapt:
                options = alternatives(meter, api, fields, reply)
                message = hypotheses.decision(order, options, str(exc))
            else:
                message = prompt(order, fields, "Previous design rejected. Correct this problem: "+str(exc))
            continue
        ref = version(graph)
        with meter.guard.commit("L3", "dispatch-"+ref):
            db.send("control", "L3", "L2", "dispatch", plan=ref, definition=graph)
        if revisions:
            invalidate(meter, revisions[-1], graph, states)
        revisions.append(graph)
        meter.totals["plan_ok"] = True
        module, lineage = execute(meter, graph, ref, api, states, cache)
        first.setdefault(api["name"], module)
        states["assembly"] = "Running"
        functions = list(specs.values())
        result = meter.test("assembly", module, functions)
        ok = passes(result, functions)
        states["assembly"] = "Accepted" if ok else "Rejected"
        if not ok:
            require(result["verdict"] == "Fail", "indeterminate assembly")
            db.send("observation", "L2", "L3", "ReviewGraph", graph=ref,
                    target=version(module), observation=version(result))
            if adapt and meter.totals["plan_calls"] == 1:
                fields = diagnose(api, result)
                previous = ref
                locked = {k: v for k, v in graph["terms"].items() if k not in fields}
                options = alternatives(meter, api, fields, reply)
                message = hypotheses.decision(order, options, result["errors"][0])
                meter.totals["repairs"] += 1
                continue
        g2 = db.put("L3", "g2", dict(g1=g1, route="synthesis", revisions=revisions, active=ref,
                    plugins=plugins.manifest(selection), quality_loop=meter.loop, normalization="bound-v2"))
        if not ok:
            raise Halt("plan did not satisfy examples", "Exhausted")
        return module, lineage, g2
