"""A bounded hypothesis about a use site. Inspect syntax only, never run the source.

Compare independent items of the same public input. Follow simple local definitions
and enclosing conditions. The destination retains its other operations, including
any downstream users. A match is permission to *test* a change, not equivalence.
"""
import ast
from collections import Counter

from ..plant import Halt, version
from . import reinvest, salvage, session
from .work import content


PURE = (ast.Name,ast.Load,ast.BinOp,ast.UnaryOp,ast.Constant,ast.Add,ast.Sub,ast.Mult,
        ast.FloorDiv,ast.Mod,ast.USub,ast.UAdd,ast.Compare,ast.Lt,ast.LtE,ast.Gt,
        ast.GtE,ast.Eq,ast.NotEq,ast.Not,ast.And,ast.Or,ast.BoolOp)


def describe(node,env):
    """Return the one live input, its origin and the transformation relative to it."""
    nodes = list(ast.walk(node))
    if len(nodes)>32 or any(type(n) not in PURE or
            type(n) is ast.Constant and type(n.value) is not int for n in nodes):
        return
    reads = {n.id for n in nodes if type(n) is ast.Name}
    if len(reads)!=1 or not reads<=env.keys():
        return
    name, = reads
    expr = ast.parse(ast.unparse(node),mode="eval").body
    for n in ast.walk(expr):
        if type(n) is ast.Name:
            n.id = "value"
    return name,env[name],ast.unparse(expr)


def plain(fn):
    a = fn.args
    return (len(a.args)==1 and not (a.posonlyargs or a.kwonlyargs or a.vararg or a.kwarg
            or a.defaults or a.args[0].annotation or fn.decorator_list or fn.returns
            or fn.type_params))


def sites(fn):
    """Local single definitions inside a map, or its explicitly applied scalar helper."""
    if not plain(fn) or fn.args.args[0].arg!="xs":
        return
    nodes = list(ast.walk(fn))
    # Refuse mutation/aliases before inferring a direct map over the public input.
    roots = {n.iter for n in nodes if isinstance(n,(ast.For,ast.comprehension))}
    if any(isinstance(n,(ast.Nonlocal,ast.Global,ast.NamedExpr,ast.AugAssign,ast.Delete,
                         ast.ClassDef,ast.Import,ast.ImportFrom,ast.With,ast.Try,ast.AsyncFunctionDef))
           or isinstance(n,ast.Name) and n.id=="xs" and n not in roots
           or isinstance(n,ast.comprehension) and n.is_async for n in nodes):
        return
    writes = Counter(n.id for n in ast.walk(fn) if isinstance(n,ast.Name) and
                     isinstance(n.ctx,ast.Store))
    if writes["xs"]:
        return

    def block(body,env,guards):
        if len(guards)>4:
            return
        for stmt in body:
            if isinstance(stmt,ast.If):
                test = describe(stmt.test,env)
                if not test:
                    return
                if isinstance(stmt.test,ast.Compare):
                    yield "condition",guards,test,stmt.test
                yield from block(stmt.body,env.copy(),guards+[(test[1:],True)])
                otherwise = guards+[(test[1:],False)]
                yield from block(stmt.orelse,env.copy(),otherwise)
                # A prior early return restricts the remaining statements.
                if stmt.orelse or not isinstance(stmt.body[-1],(ast.Return,ast.Continue)):
                    return
                guards = otherwise
                continue
            if isinstance(stmt,ast.Return):
                return
            if not (isinstance(stmt,ast.Assign) and len(stmt.targets)==1 and
                    type(stmt.targets[0]) is ast.Name):
                return
            target = stmt.targets[0].id
            if writes[target]!=1 or target in env:
                return
            key = describe(stmt.value,env)
            if key:
                if isinstance(stmt.value,(ast.BinOp,ast.Compare,ast.BoolOp)):
                    role = "transform" if isinstance(stmt.value,ast.BinOp) else "condition-value"
                    yield role,guards,key,stmt.value
                env[target] = key[1] if key[2]=="value" else version(list(key[1:]))

    for stmt in fn.body:
        if (isinstance(stmt,ast.For) and isinstance(stmt.iter,ast.Name) and stmt.iter.id=="xs"
                and isinstance(stmt.target,ast.Name) and writes[stmt.target.id]==1):
            yield from block(stmt.body,{stmt.target.id:"item"},[])
        if not (isinstance(stmt,ast.Return) and type(stmt.value) is ast.ListComp):
            continue
        comp = stmt.value
        if len(comp.generators)!=1 or not isinstance(comp.elt,ast.Call):
            continue
        gen,call = comp.generators[0],comp.elt
        if not (not gen.ifs and isinstance(gen.iter,ast.Name) and gen.iter.id=="xs"
                and isinstance(gen.target,ast.Name) and isinstance(call.func,ast.Name)
                and len(call.args)==1 and not call.keywords and isinstance(call.args[0],ast.Name)
                and call.args[0].id==gen.target.id and not writes[call.func.id]):
            continue
        helpers = [s for s in fn.body if type(s) is ast.FunctionDef and s.name==call.func.id]
        if len(helpers)==1 and plain(helpers[0]) and helpers[0].lineno<stmt.lineno:
            helper = helpers[0]
            yield from block(helper.body,{helper.args.args[0].arg:"item"},[])


def index(draft,wanted):
    try:
        tree = ast.parse(draft["text"])
        if len(list(ast.walk(tree)))>900:
            return []
        defs = [f for f in tree.body if type(f) is ast.FunctionDef and f.name in wanted]
        if len({f.name for f in defs})!=len(defs):
            return []
        sites_found = [(f.name,role,guards,key,node) for f in defs
                       for role,guards,key,node in sites(f) if node.lineno==node.end_lineno]
        return sites_found if len(sites_found)<=20 else []
    except (ValueError,SyntaxError,RecursionError,OverflowError):
        return []


def substitute(order,base,node,local,pattern):
    # Reparse and check the whole tree. A different precedence or source span is a veto.
    try:
        expr = ast.parse(pattern,mode="eval").body
        for child in ast.walk(expr):
            if isinstance(child,ast.Name):
                child.id = local
        raw = base["text"]
        tree = ast.parse(raw)
        lines = raw.splitlines(keepends=True)
        line = lines[node.lineno-1].encode()
        lines[node.lineno-1] = (line[:node.col_offset]+ast.unparse(expr).encode()+
                                 line[node.end_col_offset:]).decode()
        text = content("".join(lines),order)

        class AtSite(ast.NodeTransformer):
            def generic_visit(self,other):
                if (type(other) is type(node) and other.lineno==node.lineno
                        and other.col_offset==node.col_offset):
                    return expr
                return super().generic_visit(other)
        if ast.dump(AtSite().visit(tree))==ast.dump(ast.parse(text)):
            return text
    except (ValueError,SyntaxError,RecursionError,OverflowError,Halt,IndexError):
        return


def match(order,base,donors,seen):
    failures = [r for r in base["trace"]["conditions"] if r["result"] not in ("passed","unobserved")]
    wanted = {r["name"] for r in failures}
    targets = index(base,wanted)
    log = dict(active=base["number"],inputs=[d["number"] for d in donors],
               failed=[r["id"] for r in failures],targets=len(targets),inspected=0,
               matches=0,decision="no target" if not targets else "no correspondence")
    choice = None
    for d in donors if targets else []:
        entries = index(d,wanted)
        log["inspected"] += len(entries)
        for unit,role,guards,(name,origin,old),node in targets:
            for src,kind,when,(local,prior,new),other in entries:
                if ((unit,role,guards,origin)!=(src,kind,when,prior) or old==new):
                    continue
                identity = node.lineno,node.col_offset,new
                if choice:
                    if identity!=choice[0]:
                        log.update(matches=2,decision="ambiguous")
                        return log,None
                    continue
                edit = dict(unit=unit,role=role,guards=guards,origin=origin,source_name=local,
                            target_name=name,source_line=other.lineno,target_line=node.lineno,
                            prior=old,proposed=new)
                choice = identity,d,edit,node
    if choice:
        _,d,edit,node = choice
        text = substitute(order,base,node,edit["target_name"],edit["proposed"])
        log.update(matches=1,decision="unavailable" if not text else
                   "already tested" if text in seen else "propose")
        if log["decision"]=="propose":
            return log,(d,edit,text)
    return log,None


def defer(base,left):
    missing = {r["name"] for r in base["trace"]["conditions"] if r["result"]!="passed"}
    return bool(left and len(missing)>1)


def attempt(cell,order,drafts,current,put,integrate,limit):
    base = current()
    if (order.get("linkage")!="dag/1" or not salvage.observed(base)
            or base["screen"]["verdict"]=="Pass" or len(drafts)<2
            or any(d["plan"]["route"]=="transplant" for d in drafts)):
        return
    left = session.allowance(cell)["calls"]
    if len(drafts)+left>=limit or not reinvest.fits(cell,[1600]*left,1+left):
        return
    others = [d for d in drafts if d["text"]!=base["text"] and
              d["plan"]["route"] not in ("reclaim","reuse")]
    if not others:
        return
    if defer(base,left):
        log = dict(active=base["number"],inputs=[d["number"] for d in others],
                   failed=[r["id"] for r in base["trace"]["conditions"] if r["result"]!="passed"],
                   inspected=0,matches=0,decision="defer")
        choice = None
    else:
        log,choice = match(order,base,others,{d["text"] for d in drafts})
    ref = put("opportunity",log,base["decision"],*(d["decision"] for d in others))
    if choice:
        donor,edit,text = choice
        proof = put("transplant",dict(inputs=[base["number"],donor["number"]],
                    active=base["number"],product=version(text),edit=edit,reserved=left),
                    ref,base["decision"],donor["decision"],base["sources"][edit["unit"]])
        integrate(text,"transplant",parent=proof)
