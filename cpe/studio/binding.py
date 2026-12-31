"""Propose one local rename under the linked contract. Never execute the draft."""
import ast
from graphlib import TopologicalSorter
from itertools import accumulate
import symtable

from ..generative import worker


def _closed(scope, allowed):
    return (all(not (s.is_global() and s.is_referenced()) or s.get_name() in allowed
                for s in scope.get_symbols())
            and all(_closed(s,allowed) for s in scope.get_children()))


def separate(order, draft):
    """Keep calls and every other byte intact. The original screen must run again."""
    text = draft.get("text")
    if (order.get("kind")!="library" or order.get("linkage")!="dag/1"
            or draft.get("screen")!=dict(verdict="Fail",checked=0,errors=["ValueError function reference"])
            or type(text) is not str or len(text)>8192 or "<|" in text):
        return
    try:
        data = text.encode()
        if len(data)>8192:
            return
        public = {a["name"] for a in order["api"]}
        tree = ast.parse(text)
        if (not 1<=len(public)==len(order["api"])<=6 or public & (worker.HELPERS | worker.BUILTINS.keys())
                or not all(type(f) is ast.FunctionDef for f in tree.body)
                or sorted(f.name for f in tree.body)!=sorted(public)):
            return
        scopes = symtable.symtable(text,"<draft>","exec").get_children()
        # Python 3.14 also emits sibling annotation scopes for ordinary defs.
        scopes = [scope for scope in scopes if scope.get_type()!="annotation"]
        offsets = list(accumulate(map(len,data.splitlines(keepends=True)),initial=0))
        params = {n.arg for n in ast.walk(tree) if isinstance(n,ast.arg)}
        reserved = params | public | {n.id for n in ast.walk(tree) if isinstance(n,ast.Name)}
        edits, replacements, contracts = [], [], {}
        for fn,scope in zip(tree.body,scopes,strict=True):
            if scope.get_name()!=fn.name or not _closed(scope,public | worker.BUILTINS.keys()):
                return
            nodes = list(ast.walk(fn))
            # Only a plain assignment in the function body establishes a local.
            # No loop/comprehension targets, lambda parameters or earlier reads.
            stores = {s.targets[0]:s for s in fn.body if type(s) is ast.Assign
                      and len(s.targets)==1 and type(s.targets[0]) is ast.Name}
            for old in sorted(public & {t.id for t in stores}):
                fresh = "local_"+old
                symbol = scope.lookup(old)
                if old in params or fresh in reserved or not (symbol.is_local() and symbol.is_assigned()):
                    return
                reserved.add(fresh)
                first = next(t for t in stores if t.id==old)
                bound = stores[first]
                for n in nodes:
                    if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id==old:
                        return
                    if not isinstance(n,ast.Name) or n.id!=old:
                        continue
                    if (isinstance(n.ctx,ast.Store) and n not in stores or n is not first and
                            (n.lineno,n.col_offset)<(bound.end_lineno,bound.end_col_offset)):
                        return
                    start = offsets[n.lineno-1]+n.col_offset
                    end = offsets[n.end_lineno-1]+n.end_col_offset
                    if data[start:end]!=old.encode():
                        return
                    replacements.append((start,end,fresh.encode()))
                    n.id = fresh
                edits.append(dict(function=fn.name,old=old,new=fresh))

            calls = {n.func for n in nodes if isinstance(n,ast.Call) and isinstance(n.func,ast.Name)
                     and n.func.id in public and len(n.args)==1 and not n.keywords}
            if any(n not in calls for n in nodes if isinstance(n,ast.Name) and n.id in public):
                return
            contracts[fn.name] = dict(args=["xs"],uses={n.id for n in calls})
        if not edits:
            return
        worker.validate(tree,contracts)
        TopologicalSorter({k:v["uses"] for k,v in contracts.items()}).prepare()
        for start,end,new in sorted(replacements,reverse=True):
            data = data[:start]+new+data[end:]
        body = data.decode()
        if len(data)<=16000 and ast.dump(ast.parse(body))==ast.dump(tree):
            yield dict(kind="local",names=edits),body
    except (ValueError, SyntaxError, RecursionError, OverflowError, KeyError, TypeError):
        return
