"""Propose a separate version under the linked contract. Never execute the draft."""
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


def _guarded(fn):
    """Prove the local receiver, key and lifetime, or decline the entire edit."""
    nodes = list(ast.walk(fn))
    # Only a fresh literal in an unconditional, single binding. Neither input
    # dictionaries nor values obtained from other calls are eligible.
    created = {s.targets[0].id:s for s in fn.body if type(s) is ast.Assign and
               len(s.targets)==1 and type(s.targets[0]) is ast.Name and
               type(s.value) is ast.Dict and not s.value.keys}
    parent = {c:n for n in nodes for c in ast.iter_child_nodes(n)}
    changes = []
    for delete in [n for n in nodes if type(n) is ast.Delete]:
        item, = delete.targets
        if not (type(item) is ast.Subscript and type(item.value) is ast.Name and
                type(item.slice) is ast.Name):
            raise ValueError
        table,key = item.value.id,item.slice.id
        binding = created[table]
        if (table in (key,"xs") or binding.end_lineno>=delete.lineno or
                any(type(n) is ast.Name and n.id==table and type(n.ctx) is ast.Store
                    and n is not binding.targets[0] for n in nodes)):
            raise ValueError
        # A positive membership test must dominate this exact deletion. Keep
        # only reads, local arithmetic and list appends in the intervening path.
        guard = parent[delete]
        if type(guard) is not ast.If or delete not in guard.body:
            raise ValueError
        test = guard.test
        if not (type(test) is ast.Compare and len(test.ops)==1 and type(test.ops[0]) is ast.In
                and type(test.left) is ast.Name and test.left.id==key
                and type(test.comparators[0]) is ast.Name and test.comparators[0].id==table):
            raise ValueError
        for stmt in guard.body[:guard.body.index(delete)]:
            if type(stmt) is ast.Assign and len(stmt.targets)==1 and type(stmt.targets[0]) is ast.Name:
                if stmt.targets[0].id in (key,table):
                    raise ValueError
                expr = stmt.value
            elif (type(stmt) is ast.Expr and type(stmt.value) is ast.Call and
                  type(stmt.value.func) is ast.Attribute and stmt.value.func.attr=="append"
                  and type(stmt.value.func.value) is ast.Name and len(stmt.value.args)==1
                  and not stmt.value.keywords):
                expr = stmt.value.args[0]
            else:
                raise ValueError
            if any(not isinstance(n,(ast.Name,ast.Load,ast.Subscript,ast.Constant,
                                     ast.BinOp,ast.operator)) for n in ast.walk(expr)):
                raise ValueError
        # No escaping aliases, mutation through a call or intervening rebind.
        for ref in nodes:
            if type(ref) is ast.arg and ref.arg==table:
                raise ValueError
            if type(ref) is not ast.Name or ref.id!=table or ref is binding.targets[0]:
                continue
            p = parent[ref]
            if not (ref.lineno>binding.end_lineno and (
                    (type(p) is ast.Subscript and p.value is ref) or
                    (type(p) is ast.Compare and len(p.ops)==1 and
                     isinstance(p.ops[0],(ast.In,ast.NotIn)) and p.comparators[0] is ref) or
                    (type(p) is ast.Attribute and p.attr in ("get","keys","values","items")) or
                    (type(p) in (ast.If,ast.IfExp) and p.test is ref))):
                raise ValueError
        changes.append((guard,delete,table,key,binding.lineno))
    for guard,delete,table,key,start in changes:
        guard.body[guard.body.index(delete)] = ast.Expr(value=ast.Call(
            func=ast.Attribute(value=ast.Name(id=table,ctx=ast.Load()),attr="pop",ctx=ast.Load()),
            args=[ast.Name(id=key,ctx=ast.Load())],keywords=[]))
        yield dict(function=fn.name,binding=start,guard=guard.lineno,line=delete.lineno,
                   owner=table,key=key)


def _lift(fn,scope,available):
    """Move a closed unary computation to a fresh worker helper, without capture."""
    nested = fn.body[0]
    if type(nested) is not ast.FunctionDef:
        return
    name = nested.name
    arg, = nested.args.args
    if (not available or name.startswith("__") or arg.arg.startswith("__") or name=="xs" or name in worker.BUILTINS or
            name in worker.HELPERS or arg.arg in worker.BUILTINS or name==arg.arg):
        raise ValueError
    child, = [s for s in scope.get_children() if s.get_name()==name]
    def closed(s):
        return (all(not v.is_nonlocal() and not v.is_free() and
                    (not v.is_global() or v.get_name() in worker.BUILTINS)
                    for v in s.get_symbols()) and all(closed(c) for c in s.get_children()))
    if not closed(child):
        raise ValueError
    # Only calls, all after the defining statement. No passing or inspecting
    # a function object, no default arguments or other deferred evaluation.
    outer = list(ast.walk(fn))
    calls = {n.func for n in outer if type(n) is ast.Call and type(n.func) is ast.Name
             and n.func.id==name and len(n.args)==1 and not n.keywords}
    if (not calls or any(type(n) is ast.Lambda for n in outer) or
            any(n.lineno<=nested.end_lineno for n in calls) or
            any(type(n) is ast.Name and n.id==name and n not in calls for n in outer)):
        raise ValueError
    for node in ast.walk(nested):
        if type(node) is ast.Name:
            if arg.arg!="xs" and node.id=="xs":
                raise ValueError
            if node.id==arg.arg:
                node.id="xs"
    arg.arg = "xs"
    fresh = available.pop(0)
    for n in calls:
        n.id = fresh
    nested.name = fresh
    fn.body.pop(0)
    return dict(function=fn.name,local=name,helper=fresh,line=nested.lineno),nested


def expose(order,draft):
    """One role-preserving proposal on a verified refusal. Never run original code."""
    text = draft.get("text")
    report = draft.get("screen")
    if (order.get("kind")!="library" or order.get("linkage")!="dag/1"
            or type(text) is not str or len(text)>8192 or "<|" in text):
        return
    for kind in ("FunctionDef","Delete"):
        if report==dict(verdict="Fail",checked=0,errors=["ValueError forbidden "+kind]):
            break
    else:
        return
    try:
        tree = ast.parse(text)
        api = {a["name"] for a in order["api"]}
        if (len(text.encode())>8192 or not 1<=len(api)==len(order["api"])<=6 or
                api & (worker.HELPERS | worker.BUILTINS.keys()) or
                any(type(f) is not ast.FunctionDef for f in tree.body) or
                sorted(f.name for f in tree.body)!=sorted(api) or
                sum(1 for _ in ast.walk(tree))>900):
            return
        edits,helpers = [],[]
        if kind=="Delete":
            for fn in tree.body:
                edits.extend(_guarded(fn))
        else:
            scopes = [s for s in symtable.symtable(text,"<draft>","exec").get_children()
                      if s.get_type()!="annotation"]
            available = sorted(worker.HELPERS-{n.id for n in ast.walk(tree) if type(n) is ast.Name})
            for fn,scope in zip(tree.body,scopes,strict=True):
                change = _lift(fn,scope,available)
                if change:
                    edits.append(change[0])
                    helpers.append(change[1])
        if not edits or len(edits)>4:
            return
        tree.body.extend(helpers)
        functions = {fn.name for fn in tree.body}
        contracts = {fn.name:dict(args=["xs"],uses={n.func.id for n in ast.walk(fn)
                     if type(n) is ast.Call and type(n.func) is ast.Name and n.func.id in functions})
                     for fn in tree.body}
        worker.validate(tree,contracts)
        TopologicalSorter({k:v["uses"] for k,v in contracts.items()}).prepare()
        body = ast.unparse(ast.fix_missing_locations(tree))+"\n"
        if (len(body.encode())<=16000 and "<|" not in body and
                ast.dump(ast.parse(body))==ast.dump(tree)):
            return dict(kind=kind,evidence=edits),body
    except (ValueError,SyntaxError,RecursionError,OverflowError,KeyError,TypeError):
        return


def notice(kind):
    operation = {"Delete":"del statement","FunctionDef":"nested function definition"}[kind]
    return ("The last implementation was refused: ValueError forbidden "+kind+
            ". The "+operation+" is outside this execution contract.\n")
