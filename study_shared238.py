"""E238 q2, post-seal assistance only. Hoist two closed local maps in ONE draft."""
import ast
from datetime import date, timedelta
from pathlib import Path
import symtable
import sys

from cpe.generative import worker
from cpe.plant import Halt, encode, require, version
from cpe.studio import binding, contextual, instruments
from cpe.studio.work import content
from study_movement153 import outcomes
from study_outcome import receipts


G1 = "f56e7c04c0986ab2b44629a05707dc088cf4d45b2d35e9dde24268120340f7da"
STOP = dict(checked=0,errors=["ValueError forbidden FunctionDef"],verdict="Fail")


def local(fn,public):
    """One closed scalar return and one direct use on an item of xs."""
    require(contextual.plain(fn) and fn.args.args[0].arg=="xs","public signature")
    inner = fn.body[0]
    require(type(inner) is ast.FunctionDef and contextual.plain(inner)
            and inner.name not in public | {"xs"} | worker.BUILTINS.keys(),"local signature")
    ret, = inner.body
    require(type(ret) is ast.Return and ret.value is not None,"single return")
    formal = inner.args.args[0].arg
    key = contextual.describe(ret.value,{formal:"item"})
    require(key and all(type(n.right) is ast.Constant and n.right.value>0
                        for n in ast.walk(ret.value) if type(n) is ast.BinOp
                        and isinstance(n.op,(ast.FloorDiv,ast.Mod))),"open or partial operation")
    # Count every use, including stores, not only calls. Do not change escaping
    # values, shadowed bindings, default arguments or nested closures.
    nodes = [n for s in fn.body[1:] for n in ast.walk(s)]
    require(not any(isinstance(n,(ast.Lambda,ast.FunctionDef,ast.NamedExpr,
                                  ast.ClassDef,ast.AsyncFunctionDef)) for n in nodes),"scope")
    ref, = [n for n in nodes if type(n) is ast.Name and n.id==inner.name]
    call, = [n for n in nodes if type(n) is ast.Call and n.func is ref]
    arg, = call.args
    require(not call.keywords and type(arg) is ast.Name,"not a direct call")
    target, = [n for n in nodes if type(n) is ast.Name and n.id==arg.id
               and type(n.ctx) is ast.Store]
    xs, = [n for n in nodes if type(n) is ast.Name and n.id=="xs"]
    loop, = [n for n in nodes if isinstance(n,(ast.For,ast.comprehension))
             and n.target is target and n.iter is xs]
    if type(loop) is ast.For:
        require(any(call in ast.walk(s) for s in loop.body),"outside loop")
    else:
        require(any(type(n) is ast.ListComp and n.generators==[loop]
                    and call in ast.walk(n.elt) for n in nodes),"outside comprehension")
    return key[2],ref,dict(unit=fn.name,definition=inner.lineno,call=call.lineno,
                           local=inner.name,formal=formal,actual=arg.id)


def share(order,draft):
    """Static proposal only. No source execution and no access to expected values."""
    try:
        if order.get("linkage")!="dag/1" or draft["screen"]!=STOP:
            return
        text = draft["text"]
        if len(text.encode())>16001 or "<|" in text:
            return
        public = {a["name"] for a in order["api"]}
        tree = ast.parse(text)
        require(len(tree.body)==len(public)==len(order["api"])==2 and
                all(type(f) is ast.FunctionDef for f in tree.body) and
                {f.name for f in tree.body}==public,"different interfaces")
        used = public | {n.id for n in ast.walk(tree) if type(n) is ast.Name}
        helper = min(worker.HELPERS-used)
        pair = [local(f,public) for f in tree.body]
        require(pair[0][0]==pair[1][0],"different operations")
        for fn,(_,ref,_) in zip(tree.body,pair,strict=True):
            fn.body.pop(0)
            ref.id = helper
        expr = ast.parse(pair[0][0],mode="eval").body
        for n in ast.walk(expr):
            if type(n) is ast.Name:
                n.id = "xs"
        definition = ast.parse(f"def {helper}(xs): return "+ast.unparse(expr)).body[0]
        tree.body.append(definition)
        worker.validate(tree,{name:dict(args=["xs"],uses=[helper] if name in public else [])
                              for name in public | {helper}})
        proposal = content(ast.unparse(tree),order)
        require(ast.dump(tree)==ast.dump(ast.parse(proposal)),"different parse")
        scopes = symtable.symtable(proposal,"<proposal>","exec").get_children()
        require(all(binding._closed(s,{helper} | worker.BUILTINS.keys()) for s in scopes),
                "unresolved reference")
        return dict(helper=helper,origins=[p[2] for p in pair],operation=version(pair[0][0])),proposal
    except (Halt,ValueError,TypeError,KeyError,IndexError,OverflowError,RecursionError,SyntaxError):
        return


def coverage(order,source):
    """Independent public-G1 check, not part of selection. No draft-derived oracle."""
    pages,art = [a["name"] for a in order["api"]]
    def totals(xs):
        return [(date(y+1,1,1)-date(y,1,1)).days for y in xs]
    def artwork(xs):
        return [y for y in dict.fromkeys(xs) if (date(y,3,1)-timedelta(days=1)).day==29]
    def measure(groups):
        cases = {k:[dict(args=[xs],expected=rule(xs)) for xs in groups]
                 for k,rule in ((pages,totals),(art,artwork))}
        hits = outcomes(order,source,cases)
        require(hits is not None,"incomplete observation")
        n = len(groups)
        return dict(lists=n,passed={pages:sum(i<=n for i in hits),art:sum(i>n for i in hits)})
    years = range(1600,2400)
    sequence = [2000,1900,1600,2000,2399,1600,1800,1700,1996,1904]*2
    # Repeat each year amid other requests, including leap centuries.
    return dict(single=measure([[y] for y in years]),
                mixed=measure([[y,2000,1600,y,1900,2000] for y in years]),
                prefix=measure([sequence[:n] for n in range(21)]))


def study():
    history,variants,versions = {},{},{}
    for style in ("unit","alone","reclaim","composemap"):
        for suffix in "ab":
            mode = "base"+style+suffix
            order,book,_ = receipts(Path("records/e238"),mode,"q2")
            require(version(order)==G1 and len(book["attempts"])==5,"different order or run")
            history[mode] = []
            for draft in book["attempts"]:
                key = version(draft["text"])
                history[mode].append(key)
                require(draft["screen"]==STOP,"different original failure")
                if key in variants:
                    continue
                variants[key] = dict(proposed=False,public_pass=False)
                choice = share(order,draft)
                if not choice:
                    continue
                proof,text = choice
                screen = instruments.incident(order,text)
                require(screen["verdict"] in ("Pass","Fail"),"incomplete inspection")
                variants[key] = dict(proposed=True,proof=proof,product=version(text),
                                     checked=screen["checked"],public_pass=screen["verdict"]=="Pass")
                versions[key] = text
    all_keys = [k for group in history.values() for k in group]
    def counts(keys):
        return dict(total=len(keys),proposed=sum(variants[k]["proposed"] for k in keys),
                    public_pass=sum(variants[k]["public_pass"] for k in keys))
    report = dict(order=G1,history=history,variants=variants,drafts=counts(all_keys),
                  distinct=counts(variants),scope="post-seal single-draft assistance")
    report["additional"] = {k:coverage(order,text) for k,text in versions.items()
                            if variants[k]["public_pass"]}
    return report,order,versions


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()[0]))
