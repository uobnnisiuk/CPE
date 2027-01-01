"""Commission missing public units from G1, even with no executable draft."""
from ..plant import Halt, version
from . import (branching, bridge, composition, experience, instruments, pool,
               reference, reinvest, segments)


def consumer(order, provider, target):
    """Try a bounded existing family on aligned, labelled observations only."""
    job = bridge.aligned(order,provider,target)
    if not job or sum(len(e["xs"]) for e in job["examples"])>256:
        return None
    common = composition.matches(job,cross_check=True)
    if common is None:
        return None  # unresolved ambiguity in the earlier search
    if common:
        return common,composition.render(job,common[0])
    # Counted events need not be the events that start or close a group.
    options = list(segments.candidates(job))
    if 0<len(options)<=composition.MAX_CHOICES:
        return options,segments.render(job,options[0])


def develop(cell,order,current,put,integrate,infer,observe,room,*,join_only=False):
    """At most two blind commissions and one targeted rescue before ordinary local work."""
    api = {a["name"]:a for a in order["api"]}
    d = current()
    if len(api)!=2 or d["screen"]["verdict"]=="Pass":
        return
    direct = cell.style in ("part","partprep")
    complete = pool.complete(d)
    bodies,parents = {},{}
    attempted = set()
    errors = {}

    def submit(text,route,target,refs):
        if not room() or not reinvest.fits(cell,[],1):
            return
        ref = put("assembly",dict(route=route,target=target,parts=refs,
                                  product=version(text)),*refs.values())
        try:
            attempt = integrate(text,route,target,parent=ref)
        except Halt as exc:
            if str(exc)!="unusable draft":
                raise
            put("discard",dict(reason=str(exc)),ref)
            return
        put("piece-use",dict(proposal=attempt["number"],selected=attempt["selected"],
                              installed=attempt["selected"]==attempt["number"]),
            ref,attempt["decision"])

    def join():
        live = current()
        if live["screen"]["verdict"]=="Pass" or not room():
            return
        ready = pool.complete(live)
        if len(ready or complete)!=1:
            return
        provider, = ready or complete
        target, = api.keys()-{provider}
        installed = provider in ready
        if installed and provider in branching.consequences(live["trace"]["calls"],[target]):
            return
        if provider in attempted:
            return
        attempted.add(provider)
        option = consumer(order,provider,target)
        source = live["sources"][provider] if installed else parents[provider]
        evidence = put("composition",dict(provider=provider,target=target,source=source,
                       candidates=option[0] if option else []),source)
        if option:
            body = option[1]
            text = body if installed else bodies[provider]+"\n"+body
            submit(text,"combine",target if installed else "",{provider:source,target:evidence})

    join()
    if join_only:
        return
    if cell.style=="allocate":
        # A blind call needs a path back to a tested product. Budget the pair,
        # two possible joins, an assembly and a repair before buying predictions.
        reserve = sum(len(a["tests"]) for a in api.values())+4
        if d["units"] or room()<4 or not reinvest.fits(cell,[900,900,1600],reserve):
            return
    for name,a in api.items():
        live = current()
        if live["screen"]["verdict"]=="Pass":
            return
        if name in pool.complete(live) or name in complete:
            continue
        if cell.style=="allocate" and (room()<2 or not reinvest.fits(
                cell,[900,1600],len(a["tests"])+2)):
            break
        if not room() or not reinvest.fits(cell,[900],len(a["tests"])+1):
            break
        message = reference.question(order,name,direct=direct)
        if cell.style.endswith("prep"):
            card = experience.rechecked(order)
            put("preparation",card)
            message = experience.advise(card,message)
        kind = "direct" if direct else "reference"
        spec = put("piece-spec",dict(order=version(order),kind=kind,target=name,
                                     instructions=message),live["candidate"])
        body = message["start"]+infer("piece" if direct else "properties","L1",message,900)
        node = put("piece-source",dict(target=name,kind=kind,source=body),spec)
        outcome,checked,refs,witness = reference.measure(body,name,a["tests"],observe)
        parents[name] = put("piece-result",dict(target=name,kind=kind,source=node,
                   outcome=outcome,checked=checked,witness=witness),node,*refs)
        bodies[name] = body
        if outcome=="consistent":
            complete.add(name)
            if name in live["units"]:
                submit(body,"component",name,{name:parents[name]})
            join()
        elif witness:
            errors[name] = witness

    # A contradicted piece can still be a repair target, never an oracle.
    if current()["screen"]["verdict"]=="Pass":
        return
    if len(bodies)==2:
        submit("\n".join(bodies.values()),"assemble","",parents)
    if len(complete)==1 and not pool.complete(current()) and room() and reinvest.fits(cell,[1600],1):
        provider, = complete
        target, = api.keys()-complete
        if provider not in bodies:
            return
        msg = branching.instructions(order,plan=dict(route="local",target=target))
        context = dict(available=provider,implementation=bodies[provider],
                       rejected_prediction=errors.get(target))
        if cell.style=="allocate":
            context.pop("rejected_prediction")
            if target in errors:
                context["public_counterexample"] = {k:errors[target][k] for k in ("input","required")}
        msg["text"] += ("\nOne provisional function passed its public examples. Reuse it if its "
                        "meaning fits. Drop any contradicted prediction. Implement only the "
                        "remaining function. Data:\n"+instruments.compact(context)[:2900])
        msg["start"] = "def "+target+"(xs):\n"
        reply = infer("retry","L1",msg,1600)
        body = reply if reply.lstrip().startswith(msg["start"].rstrip()) else msg["start"]+reply
        ref = put("piece-repair",dict(target=target,source=body),*parents.values())
        submit(bodies[provider]+"\n"+body,"assemble","",{provider:parents[provider],target:ref})


def commission(order, name, position):
    """The two existing direct commissions share G1 and withhold all public examples."""
    from . import conditions
    msg = reference.question(order,name,direct=True)
    msg["text"] = branching.stable_request(order,"reclaim",msg["text"])
    if position:
        rules = dict(order,api=[dict(name=a["name"],purpose=a["purpose"]) for a in order["api"]])
        return conditions.assignment(msg,rules,name,position)
    return msg


def from_request(cell,order,put,integrate,infer,dispatch,*,reserve_whole):
    """Two explicitly specified outputs. One incumbent per duty, one bounded retry.

    Keep only a fully observed standalone proposal as a potential input to
    assembly. The retained examples are constraints on replacement, not QA.
    """
    from .comparison import BRIEFING
    from .work import CHECK, content
    if order.get("linkage")!="dag/1" or len(order["api"])!=2:
        return
    api = {a["name"]:a for a in order["api"]}
    if len(api)!=2 or not all(a.get("purpose") and a["tests"] for a in api.values()):
        return
    selected, evidence = {}, {}
    reserve = [1600] if reserve_whole else []
    if not reinvest.fits(cell,[900,900]+reserve,3+len(reserve)):
        return
    for repeat in (False,True):
        # First fill gaps that prevent a check of the linked product.
        for name in sorted(api,key=lambda k:k in selected):
            prior = selected.get(name)
            a = api[name]
            if prior and len(prior["passed"])==len(a["tests"]):
                continue
            if not reinvest.fits(cell,[900]+reserve,2+len(reserve)):
                break
            position = BRIEFING if repeat and cell.style!="unitfirst" else ""
            msg = commission(order,name,position)
            if len(msg["text"].encode())>6100:
                continue
            slot = cell.totals["calls"]+1
            spec = put("duty-spec",dict(order=version(order),target=name,slot=slot,
                       position=position,instructions=msg,previous=evidence.get(name)))
            raw = msg["start"]+infer("piece","L1",msg,900)
            source = put("duty-source",dict(target=name,source=raw,slot=slot),spec)
            view = dict(order,api=[a])
            check, passed, body = None, None, None
            try:
                body = content(raw,view)
            except Halt as exc:
                if str(exc)!="unusable draft":
                    raise
            if body:
                check = dispatch("duty-check","L1",lambda:cell.tool("L1",CHECK,view,body),
                                 dict(view=version(view),text=body))
                trace = branching.trace(view,check)
                if (set(trace["calls"])=={name} and
                        all(r["result"]!="unobserved" for r in trace["conditions"])):
                    passed = trace["passed"]
            take = passed is not None and (not prior or set(passed)>set(prior["passed"]))
            result = put("duty-result",dict(target=name,slot=slot,source=source,
                         screen=check,passed=passed,retained=take),source)
            evidence[name] = result
            if take:
                selected[name] = dict(body=body,passed=passed,ref=result)
    if selected.keys()!=api.keys() or not reinvest.fits(cell,[],1):
        put("assembly-deferred",dict(available=list(selected),last=evidence))
        return
    refs = {k:selected[k]["ref"] for k in api}
    text = "\n".join(selected[k]["body"] for k in api)
    parent = put("duty-assembly",dict(route="assemble",parts=refs,product=version(text)),*refs.values())
    try:
        integrate(text,"assemble",parent=parent)
    except Halt as exc:
        if str(exc)!="unusable draft":
            raise
        put("discard",dict(reason=str(exc)),parent)
