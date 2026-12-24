"""Study a recurring failure on a copy, without re-evaluating branch predicates."""
import ast

from ..generative.worker import exact
from ..plant import encode, require, version
from ..resources import Device, Need
from . import differential, instruments as io


def stalled(book):
    """One unchanged public failure vector. No inference from an unknown or partial test."""
    if len(book) < 2:
        return False
    a,b = [r["screen"] for r in book[-2:]]
    return bool(a==b and a["verdict"]=="Fail" and a.get("failures") and
                all(" actual=" in row[1] for row in a["failures"]))


def instrument(source):
    """Each count records entry into one arm or loop body, never the value of a variable."""
    if not 0 < len(source.encode()) <= 8192:
        return
    try:
        tree = ast.parse(source)
        fn, = tree.body
        if not isinstance(fn, ast.FunctionDef) or not isinstance(fn.body[-1], ast.Return):
            return
        names = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)}
        names.update(n.arg for n in ast.walk(fn) if isinstance(n, ast.arg))
        if "branch_counts" in names or fn.name=="branch_counts":
            return
        fields = []
        nodes = list(ast.walk(fn))
        for node in nodes:
            if isinstance(node,ast.If):
                labels = [(node.body,"true"), (node.orelse,"false")]
                expr = node.test
            elif isinstance(node,(ast.For,ast.While)):
                labels = [(node.body,"iteration")]
                expr = node.iter if isinstance(node,ast.For) else node.test
            else:
                continue
            title = ast.unparse(expr)
            if len(title)>128 or "<|" in title:
                return
            for body, side in labels:
                statement = ast.parse(f"branch_counts[{len(fields)}] += 1").body[0]
                body.insert(0,statement)
                fields.append(dict(line=node.lineno,expression=title,event=side))
        if not 1<=len(fields)<=12:
            return
        fn.body.insert(0,ast.parse(f"branch_counts = [0] * {len(fields)}").body[0])
        for node in nodes:
            if isinstance(node, ast.Return):
                node.value = ast.List([node.value or ast.Constant(None),
                                       ast.Name("branch_counts",ast.Load())], ast.Load())
        code = ast.unparse(ast.fix_missing_locations(tree))+"\n"
        if len(code.encode())<=8192:
            return code,fields
    except (SyntaxError, ValueError, TypeError, RecursionError, OverflowError):
        return


def measure(order, source):
    require(order["kind"]==io.CODE, "public probes only")
    trial = instrument(source)
    record = dict(original=version(source),status="unavailable",executions=0)
    if not trial:
        return record
    variant, fields = trial
    spec = dict(io.signature(order), probes=[t["args"][0] for t in order["examples"]])
    record.update(variant=version(variant), executions=4)
    # Repeat each half. The previous validator's diagnostic may have been clipped.
    a,b,c,d = [differential._observe(body,spec) for body in (source,variant,source,variant)]
    if any(result[1] for result in (a,b,c,d)) or encode(a)!=encode(c) or encode(b)!=encode(d):
        return record
    observations = []
    for i, (plain, changed, case) in enumerate(zip(a[0],b[0],order["examples"],strict=True),1):
        pair = changed.get("value")
        if ("value" not in plain or type(pair) is not list or len(pair)!=2
                or not exact(plain["value"],pair[0]) or type(pair[1]) is not list
                or len(pair[1])!=len(fields) or any(type(n) is not int or n<0 for n in pair[1])):
            return record
        observations.append(dict(case=i, counts=pair[1], different=not exact(pair[0],case["expected"]),
                                 actual=version(pair[0])))
    if not any(r["different"] for r in observations):
        return record
    return dict(record,status="observed",fields=fields, observations=observations)


DEVICE = Device("activity/1", Need("trace", "sandbox", "candidate+public/1",
                                  "activity/1", "production"),frozenset({"L1"}),measure)


def handoff(data):
    base = ("\nTwo attempts failed the same public checks. Rebuild from the specification "
            "without copying either solution. Change how you represent the evolving state.")
    if data["status"]!="observed":
        return base
    lines = []
    for i,field in enumerate(data["fields"]):
        values = [p["counts"][i] for p in data["observations"]]
        lines.append(f'L{field["line"]} {field["expression"]} {field["event"]}: {values}')
    return (base+"\nActivity in the failed implementation, counts by public example. "
            "A branch that never fires may count the wrong thing or may be legitimate. "
            "Identify what should change between iterations. Derive the correct unit and bounds "
            "from the original requirement. Discard misleading expressions.\n"+"\n".join(lines))
