"""Bounded proposals from completed attempts on the same order. No inference or execution.

Use only observed DAGs for composition. A novel layout is a hypothesis even
when each input passed all examples of one of the requested interfaces.
"""
import ast
from itertools import permutations

from ..plant import Halt, version
from . import branching, interventions, pool, reinvest
from .work import content


def observed(draft):
    return bool(draft["units"]) and all(r["result"]!="unobserved"
                                           for r in draft["trace"]["conditions"])


def closure(draft, names):
    layout = draft["trace"]["calls"]
    return interventions._reachable(dict(api=[dict(name=n) for n in names]),layout)


def joins(order, base, donor):
    """Import a strict improvement on an interface, retaining both dependency closures."""
    names = {a["name"] for a in order["api"]}
    def cases(d):
        return {k:{r["id"] for r in d["trace"]["conditions"]
                   if r["name"]==k and r["result"]=="passed"} for k in names}
    a,b = cases(base),cases(donor)
    gain = {k for k in names if a[k]<b[k]}
    if not gain or not any(a[k]-b[k] for k in names):
        return
    keep = closure(base,names-gain)
    take = closure(donor,gain)
    if any(base["units"][k]!=donor["units"][k] for k in keep & take):
        return
    yield dict(kind="transfer",roots=sorted(gain),take=sorted(take),
               retain=sorted(keep)),interventions.transfer(order,base,donor,take)


def body_variants(fn):
    """Look for locally accumulated lists that never reach a consumer."""
    if not fn.body or not isinstance(fn.body[-1],ast.Return):
        return
    ret = fn.body[-1]
    parts = ret.value.elts if isinstance(ret.value,ast.Tuple) else [ret.value]
    if not 1<=len(parts)<=2:
        return
    reads = [n for n in ast.walk(fn) if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Load)]
    appended = {n.func.value for n in ast.walk(fn) if isinstance(n,ast.Call)
                and isinstance(n.func,ast.Attribute) and n.func.attr=="append"
                and isinstance(n.func.value,ast.Name)}
    names = []
    for s in fn.body:
        if (isinstance(s,ast.Assign) and len(s.targets)==1 and isinstance(s.targets[0],ast.Name)
                and isinstance(s.value,ast.List) and not s.value.elts):
            name = s.targets[0].id
            uses = [n for n in reads if n.id==name]
            if uses and all(n in appended for n in uses):
                names.append(name)
    if len(names)==len(set(names))==len(parts):
        for outputs in permutations(names):
            original = ret.value
            items = [ast.Name(id=k,ctx=ast.Load()) for k in outputs]
            ret.value = ast.Tuple(elts=items,ctx=ast.Load()) if isinstance(original,ast.Tuple) else items[0]
            source = ast.unparse(fn)
            ret.value = original
            yield dict(kind="return",buffers=list(outputs)),source

    # A calculation repeated over the input length without reading its index
    # may instead be a per-event observation. Move only that existing expression.
    for i,stmt in enumerate(fn.body[:-1]):
        if not (i and isinstance(stmt,ast.Assign) and len(stmt.targets)==1
                and isinstance(stmt.targets[0],ast.Name) and isinstance(stmt.value,ast.ListComp)
                and len(stmt.value.generators)==1):
            continue
        loop = fn.body[i-1]
        comp = stmt.value.generators[0]
        name = stmt.targets[0].id
        if not (isinstance(loop,ast.For) and not loop.orelse and not comp.ifs
                and ast.unparse(loop.iter) in ("xs","enumerate(xs)")
                and isinstance(comp.target,ast.Name) and ast.unparse(comp.iter)=="range(len(xs))"
                and any(isinstance(p,ast.Name) and p.id==name for p in parts)):
            continue
        if any(isinstance(n,(ast.Break,ast.Continue,ast.Return)) or
               isinstance(n,ast.Name) and n.id==name for n in ast.walk(loop)):
            continue
        if any(isinstance(n,ast.Name) and n.id in (name,comp.target.id) or
               isinstance(n,ast.Call) and not isinstance(n.func,ast.Name)
               for n in ast.walk(stmt.value.elt)):
            continue
        setup,record = ast.parse(name+" = []\n"+name+".append(None)").body
        record.value.args[0] = stmt.value.elt
        fn.body[i-1:i+1] = [setup,loop]
        loop.body.append(record)
        source = ast.unparse(fn)
        loop.body.pop()
        fn.body[i-1:i+1] = [loop,stmt]
        yield dict(kind="time",buffer=name,line=stmt.lineno),source


def bindings(order, draft):
    if len(draft["text"].encode())>8192:
        return
    missing = {a["name"] for a in order["api"]}-pool.complete(draft)
    layout = draft["trace"]["calls"]
    for k in sorted(closure(draft,missing)):
        if not missing.intersection(branching.consequences(layout,[k])):
            continue
        try:
            tree = ast.parse(draft["units"][k])
            if len(tree.body)!=1 or not isinstance(tree.body[0],ast.FunctionDef):
                continue
            for action,body in body_variants(tree.body[0]):
                yield dict(action,unit=k),"\n".join(body if n==k else s for n,s in draft["units"].items())
        except (ValueError,SyntaxError,RecursionError,OverflowError):
            continue


def unshadow(order, draft):
    """Only lexical locals in a single scope. Never rename a call or free variable."""
    if (draft["screen"]!=dict(verdict="Fail",checked=0,errors=["ValueError function reference"])
            or len(draft["text"].encode())>8192):
        return
    try:
        tree = ast.parse(draft["text"])
        public = {a["name"] for a in order["api"]}
        seen = {n.id for n in ast.walk(tree) if isinstance(n,ast.Name)}
        changes = []
        for fn in tree.body:
            if not isinstance(fn,ast.FunctionDef):
                return
            nodes = [n for stmt in fn.body for n in ast.walk(stmt)]
            assigned = {t.id for n in nodes if isinstance(n,ast.Assign)
                        for t in n.targets if isinstance(t,ast.Name)}
            for name in sorted(public & assigned):
                if any(isinstance(n,(ast.Lambda,ast.comprehension,ast.FunctionDef,ast.ClassDef))
                       or isinstance(n,ast.Call) and isinstance(n.func,ast.Name)
                       and n.func.id==name for n in nodes):
                    return
                fresh = "local_"+name
                if fresh in seen or fresh in public:
                    return
                for n in nodes:
                    if isinstance(n,ast.Name) and n.id==name:
                        n.id = fresh
                changes.append(dict(function=fn.name,old=name,new=fresh))
        if changes:
            yield dict(kind="local",names=changes),ast.unparse(tree)
    except (ValueError,SyntaxError,RecursionError,OverflowError):
        return


def rebind(order, base, donor):
    """Test a consumer against the recipient's providers, regardless of its old score."""
    ready = pool.complete(base)
    if not ready:
        return
    names = {a["name"] for a in order["api"]}
    for k in sorted(names-ready):
        calls = set(donor["trace"]["calls"][k]["uses"])
        # Direct dependencies only. Leave helper replacement to ordinary transfer.
        if not calls or not calls<=ready or base["units"][k]==donor["units"][k]:
            continue
        keep = closure(base,names-{k})
        if k in keep or all(base["units"][p]==donor["units"][p] for p in calls):
            continue
        yield dict(kind="rebind",roots=[k],providers=sorted(calls),retain=sorted(keep)),(
            interventions.transfer(order,base,donor,[k]))


def consumers(order,d,*,span=False):
    """Preserve a usable producer, or test the shape of a failing call first."""
    from . import bridge, projection, shape, workshop
    fix = shape.flatten(order,d)
    if fix:
        edit,body = fix
        yield dict(edit,kind="shape"),workshop.combine(d,edit["target"],body)
    job = bridge.opportunity(order,d)
    if job:
        if span:
            from . import intervals
            if intervals.AUX.intersection(d["units"]):
                return
        edit = projection.match(job)
        if edit and edit["ties"]==1:
            yield edit,workshop.combine(d,edit["target"],projection.render(edit))
        elif span and edit is None:
            edit = intervals.match(job)
            body = intervals.render(edit) if edit else None
            if body:
                yield edit,workshop.combine(d,edit["target"],body)


def options(order,drafts,*,weave=False,bridge=False,span=False,block=False):
    active = drafts[drafts[-1]["selected"]-1]
    if order.get("linkage")!="dag/1" or active["screen"]["verdict"]=="Pass":
        return
    usable = [d for d in reversed(drafts) if observed(d)]
    roots = [active] if observed(active) else []
    roots.extend(d for d in usable if d is not active)
    done = {d["text"] for d in drafts}
    wanted = set(active["trace"]["passed"])

    def submit(parents,variants):
        for edit,source in variants:
            try:
                text = content(source,order)
            except Halt as exc:
                if str(exc)!="unusable draft":
                    raise
                continue
            if text not in done:
                done.add(text)
                yield dict(edit=edit,inputs=[d["number"] for d in parents],
                           active=active["number"],product=version(text)),text

    if block:
        from . import blocks
        for d in roots:
            yield from submit([d],blocks.propose(order,d))
        span = True
    if bridge or span:
        for d in roots:
            yield from submit([d],consumers(order,d,span=span))
        weave = True
    if weave:
        for a in roots:
            for b in usable:
                if a is not b:
                    yield from submit([a,b],rebind(order,a,b))
    pairs = [(a,b) for a in roots for b in usable if a is not b
             and set(a["trace"]["passed"])|set(b["trace"]["passed"])>wanted]
    names = {a["name"] for a in order["api"]}
    pairs.sort(key=lambda pair:(pool.complete(pair[0])|pool.complete(pair[1]))!=names)
    for a,b in pairs:
        yield from submit([a,b],joins(order,a,b))
    if weave:
        return
    for d in roots:
        yield from submit([d],bindings(order,d))
    for d in reversed(drafts):
        yield from submit([d],unshadow(order,d))
        reduced = interventions.trim_unused(order,d["text"],d["screen"])
        if reduced:
            yield from submit([d],[(dict(kind="trim"),reduced)])
    for a,b in pairs:
        gains = set(b["trace"]["passed"])-set(a["trace"]["passed"])
        if not gains or not set(a["trace"]["passed"])-set(b["trace"]["passed"]):
            continue
        amendments = interventions.interventions(order,a,b,gains)
        yield from submit([a,b],((dict(kind="hunk",**edit),text) for edit,text in amendments
                                 if edit["edit"]["scope"]=="lines"))


def finish(cell,order,drafts,current,put,integrate,limit):
    """Only after the ordinary production sequence. Retry no rejected connection."""
    if current()["screen"]["verdict"]=="Pass":
        return
    for _ in range(min(3,limit-len(drafts))):
        if not reinvest.fits(cell,[],1):
            break
        style = getattr(cell,"style",None)
        choice = next(options(order,drafts,weave=style=="weave",bridge=style=="bridge",
                              span=style=="span",block=style=="block"),None)
        if not choice:
            break
        plan,text = choice
        ref = put("salvage",plan,current()["decision"],
                  *(drafts[i-1]["decision"] for i in plan["inputs"]))
        proposal = integrate(text,"salvage",parent=ref)
        if proposal["screen"]["verdict"]=="Pass":
            return "public examples met"


def collect(cell, order, drafts, base, other, put, integrate, limit):
    """Try one existing closure-preserving join. Never spend a future writer's slot."""
    from .session import allowance
    if other["selected"]!=base["number"] or not (observed(base) and observed(other)):
        return
    choice = next(joins(order,base,other),None)
    if not choice:
        return
    edit,raw = choice
    remaining = allowance(cell)["calls"]
    if len(drafts)+remaining>=limit or not reinvest.fits(cell,[1600]*remaining,1+remaining):
        return
    text = content(raw,order)
    if any(d["text"]==text for d in drafts):
        return
    ref = put("collection",dict(edit=edit,active=base["number"],source=other["number"],
                                product=version(text),reserved=remaining),
              base["decision"],other["decision"],
              *(other["sources"][k] for k in edit["take"]),
              *(base["sources"][k] for k in edit["retain"]))
    return integrate(text,"collect",parent=ref)


def unresolved(order, drafts, live, installed):
    """A common failed input suggests a question, not a common cause."""
    if not installed or not all(map(observed,drafts)):
        return
    # Require an independent attempt after the first successful transfer,
    # and some transferred code still present in the working product.
    if not any(d["plan"]["route"]=="direct" for d in drafts[installed[0]["number"]:]):
        return
    if not any(live["units"].get(k)==d["units"][k] for d in installed
               for k in d["actual"]["changed"] if k in d["units"]):
        return
    from .instruments import compact
    api = {a["name"]:a for a in order["api"]}
    groups = {}
    seen = set().union(*(d["trace"]["passed"] for d in drafts))
    for row in live["trace"]["conditions"]:
        if row["id"] not in seen:
            args = api[row["name"]]["tests"][row["case"]-1]["args"]
            groups.setdefault(compact(args),[]).append(row)
    if not groups:
        return
    key = min(groups,key=lambda k:(-len({r["name"] for r in groups[k]}),len(k)))
    rows = groups[key]
    targets = sorted({r["name"] for r in rows})
    target = targets[0] if len(targets)==1 else ""
    msg = branching.instructions(order,plan=dict(route="local",target=target) if target else None)
    msg["text"] += ("\nCurrent untrusted module:\n"+live["text"]+
                    "\nEvery tested draft missed these public cases. Current observations: "+
                    compact(rows)+"\nReconsider the assumptions leading to this discrepancy. "
                    "Check whether the failures have a common cause. Preserve valid behavior. "
                    "Derive a general correction from the original requirements. No special cases.")
    msg["text"] = msg["text"].replace("<|","< |")
    if len(msg["text"].encode())<=6100:
        return target,msg,[r["id"] for r in rows]


def alternative(order, item, extended):
    """A screen failure is a reason to try one separate proposal, never a waiver."""
    from . import fragments
    check = item["screen"]
    if check["checked"] or check["verdict"]!="Fail":
        return
    if check["errors"]==["ValueError function reference"]:
        old = next(unshadow(order,item),None)
        if old:
            return old
        if extended:
            from . import binding
            return next(binding.separate(order,item),None)
    if check["errors"]==["ValueError unused helper"]:
        body = interventions.trim_unused(order,item["text"],check)
        if body:
            return dict(kind="trim"),body
    if check["errors"]==["ValueError function set mismatch"]:
        body = fragments.first(order,item["text"],check)
        if body:
            return dict(kind="extract"),body


def revisit(cell,order,drafts,current,put,integrate,limit,*,expose_only=False):
    """Reserve pending calls. One ordinary recovery, optional observation, one join."""
    from .session import allowance
    if order.get("linkage")!="dag/1":
        return
    def submit(route, sources, edit, raw, refs=()):
        left = allowance(cell)["calls"]
        if len(drafts)+left>=limit or not reinvest.fits(cell,[1600]*left,1+left):
            return
        try:
            text = content(raw,order)
        except Halt as exc:
            if str(exc)!="unusable draft":
                raise
            return
        if any(d["text"]==text for d in drafts):
            return
        plan = dict(edit=edit,inputs=[d["number"] for d in sources],active=current()["number"],
                    product=version(text),reserved=left)
        proof = put(route,plan,current()["decision"],*(d["decision"] for d in sources),*refs)
        return integrate(text,route,parent=proof)

    fresh = drafts[-1]
    used = {d["plan"]["route"] for d in drafts}
    if not observed(fresh):
        from .comparison import RECOVERY
        route,proposal = "reclaim",None
        if not expose_only and route not in used:
            proposal = alternative(order,fresh,cell.style in RECOVERY and cell.style!="legacy")
        if not proposal and (cell.style=="observe" or expose_only) and "exposure" not in used:
            from . import binding
            route,proposal = "exposure",binding.expose(order,fresh)
        if not proposal:
            return
        fresh = submit(route,[fresh],*proposal)
        if not fresh or current()["screen"]["verdict"]=="Pass":
            return
    if "reuse" in used or not observed(fresh) or not pool.complete(fresh):
        return
    # Compare each pair only when its second member becomes observable.
    names = {a["name"] for a in order["api"]}
    for prior in sorted(reversed(drafts[:-1]),key=lambda d:d is not current()):
        if not observed(prior) or pool.complete(prior)|pool.complete(fresh)!=names:
            continue
        base,donor = (fresh,prior) if fresh is current() else (prior,fresh)
        for edit,raw in joins(order,base,donor):
            refs = [donor["sources"][k] for k in edit["take"]]
            refs.extend(base["sources"][k] for k in edit["retain"])
            if submit("reuse",[base,donor],edit,raw,refs):
                return
