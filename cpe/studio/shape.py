"""Propose removal of one list wrapper at a failed public call boundary.

Only inspect units from the trusted exercise of the installed DAG. Neither the
observed input shape nor a TypeError proves the call caused the failure. The
caller must exercise the entire linked product again before considering it.
"""
import ast

from ..generative.worker import short
from . import branching


def _wrapped(node):
    if not isinstance(node, ast.List) or len(node.elts) != 1:
        return False
    item, = node.elts
    if isinstance(item, ast.Subscript) and isinstance(item.slice, ast.Slice):
        item = item.value
    return isinstance(item, ast.Name) and item.id == "xs"


def _proposal(source, target, span, providers):
    tree = ast.parse(source)
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        return
    fn = tree.body[0]
    if fn.name != target or [a.arg for a in fn.args.args] != ["xs"]:
        return
    nodes = list(ast.walk(fn))
    # Reject rebinding, shadowing and direct edits, even on untried paths.
    for node in nodes:
        if isinstance(node, ast.arg) and node is not fn.args.args[0] and node.arg == "xs":
            return
        if isinstance(node, ast.Name) and node.id == "xs" and isinstance(node.ctx, ast.Store):
            return
        if (isinstance(node, (ast.Attribute, ast.Subscript)) and
                isinstance(node.value, ast.Name) and node.value.id == "xs" and
                (isinstance(node, ast.Attribute) or isinstance(node.ctx, ast.Store))):
            return
    data = source.encode()
    lines = data.split(b"\n")

    def offset(line, column):
        # AST columns count UTF-8 bytes, not Unicode characters.
        return sum(len(s)+1 for s in lines[:line-1]) + column

    for call in nodes:
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                and call.func.id in providers and call.func.id in span["uses"]
                and len(call.args) == 1 and _wrapped(call.args[0])):
            continue
        outer = call.args[0]
        inner, = outer.elts
        left = offset(outer.lineno, outer.col_offset)
        right = offset(outer.end_lineno, outer.end_col_offset)-1
        # A trailing comma inside other parentheses could turn into a tuple.
        last = offset(inner.end_lineno, inner.end_col_offset)
        if data[left:left+1] != b"[" or data[right:right+1] != b"]" or data[last:right].strip():
            continue
        body = data[:left] + data[left+1:right] + data[right+1:]
        yield dict(target=target, provider=call.func.id,
                   line=span["start"] + outer.lineno-1), body.decode()


def flatten(order, d):
    """Return a unique local proposal. The line is one-based in the original module."""
    if (order.get("kind") != "library" or order.get("linkage") != "dag/1"
            or not d.get("units") or d["screen"]["verdict"] != "Fail"
            or len(d["text"].encode()) > 8192):
        return None
    trace = branching.trace(order, d["screen"])
    layout = trace["calls"]
    if (not layout or trace != d["trace"]
            or any(r["result"] == "unobserved" for r in trace["conditions"])
            or d["units"] != branching.files(d["text"], layout)):
        return None
    integers = {}
    for entry in order["api"]:
        values = [x for case in entry["tests"] for x in case["args"][0]]
        if values and all(type(x) is int for x in values):
            integers[entry["name"]] = entry["tests"]
    targets = set()
    for row in trace["conditions"]:
        name = row["name"]
        if name in integers and row["result"].endswith(" raised=TypeError"):
            case = integers[name][row["case"]-1]
            if row["result"] == (f'{name} args={short(case["args"])} '
                                 f'expected={short(case["expected"])} raised=TypeError'):
                targets.add(name)
    proposal = None
    try:
        for target in sorted(targets):
            for edit in _proposal(d["units"][target], target, layout[target], integers):
                if proposal is not None:
                    return None
                proposal = edit
    except (SyntaxError, ValueError, RecursionError, OverflowError):
        return None
    return proposal
