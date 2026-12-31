"""Recover one proposal from repeated complete DAG modules. No execution here."""
import ast
from graphlib import TopologicalSorter

from ..generative import worker
from ..plant import Halt
from .interventions import _reachable
from .work import content


def first(order, text, screen):
    """Return only a self-contained first group. Exercise it as a fresh proposal.

    A module closes as soon as its public roots and every reachable helper are
    defined. A repeated name before closure or any incomplete suffix invalidates
    the split. Never borrow definitions, even equal ones, across groups.
    """
    if (order.get("kind")!="library" or order.get("linkage")!="dag/1"
            or screen!=dict(verdict="Fail",checked=0,errors=["ValueError function set mismatch"])
            or type(text) is not str or len(text)>16001 or "<|" in text):
        return
    try:
        data = text.encode()
        if len(data)>16001:
            return
        api = {a["name"] for a in order["api"]}
        if not 1<=len(api)<=6 or len(api)!=len(order["api"]) or api & (worker.HELPERS | worker.BUILTINS.keys()):
            return
        allowed = api | worker.HELPERS
        group, layout, needed = [], {}, api.copy()
        initial = None
        count = 0
        for fn in ast.parse(text).body:
            if (type(fn) is not ast.FunctionDef or fn.name not in allowed
                    or fn.name in layout or fn.decorator_list):
                return
            calls = set()
            for node in ast.walk(fn):
                if (isinstance(node,ast.Call) and isinstance(node.func,ast.Name)
                        and node.func.id in allowed):
                    if len(node.args)!=1 or node.keywords:
                        return
                    calls.add(node.func)
            if any(n not in calls for n in ast.walk(fn)
                   if isinstance(n,ast.Name) and n.id in allowed):
                return
            deps = {n.id for n in calls}
            needed.update(deps)
            layout[fn.name] = dict(args=["xs"],uses=deps)
            group.append(fn)
            if not needed<=layout.keys():
                continue
            if _reachable(order,layout)!=layout.keys():
                return
            TopologicalSorter({k:v["uses"] for k,v in layout.items()}).prepare()
            tree = ast.Module(body=group,type_ignores=[])
            worker.validate(tree,layout)
            if not count:
                # Keep physical lines, including comments and multiline strings.
                raw = b"".join(data.splitlines(keepends=True)[:fn.end_lineno]).decode()
                initial = content(raw,order)
                if ast.dump(ast.parse(initial))!=ast.dump(tree):
                    return
            count += 1
            group, layout, needed = [], {}, api.copy()
        if count>=2 and not group:
            return initial
    except (Halt, ValueError, SyntaxError, RecursionError, OverflowError, KeyError, TypeError):
        return
