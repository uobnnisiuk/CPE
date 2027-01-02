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


def scope(order,provider,target):
    """Look for an observable relation, not proof of a dependency."""
    from . import reframe
    tests = {a["name"]:a["tests"] for a in order["api"]}
    values = tests[provider]
    keys = [{version(t["args"]) for t in tests[k]} for k in (provider,target)]
    if (keys[0]!=keys[1] or any(len(key)!=len(tests[k])
            for key,k in zip(keys,(provider,target))) or len(keys[0])<2):
        return dict(reason="unaligned")
    clash = reframe.insufficiency(order,provider,target)
    if clash:
        return dict(reason="insufficient",cases=clash)
    width = len({version(t["expected"]) for t in values})
    if width<2 or len({version(t["expected"]) for t in tests[target]})<2:
        return dict(reason="no contrast")
    indexed = all(type(t["expected"]) is list and len(t["expected"])==len(t["args"][0])
                  for t in values)
    repeated = width<len(values)
    return dict(reason="possible" if indexed or repeated else "uncertain",
                indexed=indexed,repeated=repeated)


def use_result(order,provider,target):
    """The E257 local commission. The original input remains available."""
    if "shared_value" in (provider,target):
        return
    msg = branching.instructions(order,plan=dict(route="local",target=target))
    msg["text"] = branching.stable_request(order,"cohere",msg["text"])
    msg["text"] += ("\nOnly the function body remains to be completed. No other definitions."
                    "\nThe first assignment already obtains "+provider+
                    "(xs) as shared_value. Use this value directly. Complete "
                    "only the remaining indented body. Do not repeat the header.")
    msg["start"] = "def "+target+"(xs):\n    shared_value = "+provider+"(xs)\n"
    if len(msg["text"].encode())<=6100:
        return msg


def redirect(cell,order,api,selected,evidence,target,reserve,put,integrate,infer,dispatch):
    """Consider replacing one repeat commission. A failed link keeps the parts."""
    from .work import CHECK,content
    provider, = api.keys()-{target}
    supply = selected.get(provider)
    if not supply or len(supply["passed"])!=len(api[provider]["tests"]):
        return False
    prior = selected.get(target)
    relation = scope(order,provider,target)
    msg = use_result(order,provider,target)
    ready = relation["reason"]=="possible" and msg and reinvest.fits(cell,[900]+reserve,4)
    spec = put("duty-review",dict(provider=provider,target=target,relation=relation,
               prior=prior and prior["passed"],slot=cell.totals["calls"]+1,
               action="link" if ready else "continue"),supply["ref"],evidence[target])
    if not ready:
        return False

    def try_link(body,ref,automatic):
        try:
            text = content(supply["body"]+"\n"+content(body,order),order)
        except Halt as exc:
            if str(exc)!="unusable draft":
                raise
            put("discard",dict(reason=str(exc)),ref)
            return False
        # Preflight before replacing either a standalone incumbent or the
        # remaining model opportunity. Never relax the normal whole-product gate.
        check = dispatch("link-check","L1",lambda:cell.tool("L1",CHECK,order,text),text)
        trace = branching.trace(order,check)
        hits = {k:{r["case"] for r in trace["conditions"]
                   if r["name"]==k and r["result"]=="passed"} for k in api}
        gain = hits[target]>set(prior["passed"] if prior else [])
        install = (check["verdict"]=="Pass" or (not automatic and gain
                   and hits[provider]==set(supply["passed"]) and set(trace["calls"])==set(api)
                   and all(r["result"]!="unobserved" for r in trace["conditions"])))
        link = put("duty-link",dict(provider=provider,target=target,automatic=automatic,
                   screen=check,product=text,install=install),ref,supply["ref"])
        if install:
            integrate(text,"dependent",parent=link)
        return install

    option = consumer(order,provider,target)
    if option and len(option[0])==1:
        plan = put("composition",dict(provider=provider,target=target,candidates=option[0]),spec)
        if try_link(option[1],plan,True):
            return True
    if not reinvest.fits(cell,[900]+reserve,3):
        return False
    raw = msg["start"]+infer("retry","L1",msg,900)
    ref = put("duty-consumer",dict(message=version(msg),body=raw),spec)
    if not try_link(raw,ref,False):
        # The retry was spent. Assemble the original two parts if possible.
        return None
    return True


def carry(order,observations,put):
    """Reuse one closed duty, never the other guesses in its rejected module."""
    from . import salvage
    for d in reversed(observations):
        if d["plan"]["route"] not in ("reclaim","exposure") or not salvage.observed(d):
            continue
        for a in order["api"]:
            name = a["name"]
            if name not in pool.complete(d) or d["trace"]["calls"][name]["uses"]:
                continue
            cases = [r for r in d["trace"]["conditions"] if r["name"]==name]
            local = list(range(1,len(a["tests"])+1))
            if [r["case"] for r in cases]!=local:
                continue
            ref = put("duty-carry",dict(order=version(order),target=name,step=d["number"],
                      public=[r["id"] for r in cases]),d["decision"],d["sources"][name])
            return {name:dict(body=d["units"][name],ref=ref,passed=local)}
    return {}


def reconsideration(order, outcomes, generated):
    """Identify a comparison opportunity, never infer a shared cause from failure."""
    from ..generative.worker import short
    if len(order["api"])!=2 or len(outcomes)!=2:
        return
    reports = []
    for api,row in zip(order["api"],outcomes):
        if (row["target"]!=api["name"] or row["passed"]!=[] or not row["retained"]
                or row["slot"]!=len(reports)+1):
            return
        failures = dict(row["screen"]["failures"])
        by_input = {}
        for i,t in enumerate(api["tests"],1):
            head = f'{api["name"]} args={short(t["args"])} expected={short(t["expected"])} actual='
            failure = failures.get(i,"")
            if failure.startswith(head):
                by_input[version(t["args"])] = failure[len(head):]
        reports.append(by_input)
    a,b = reports
    for key in a:
        if key in b and a[key]!="None" and b[key]!="None":
            return dict(reason="two returned mismatches",inputs=key)
    if (generated==1800 and a and a==b and set(a.values())=={"None"}
            and all(len(api["tests"])==len(a) for api in order["api"])):
        return dict(reason="both limits, only null results",inputs=list(a))


def from_request(cell,order,put,integrate,infer,dispatch,*,reserve_whole,observations=()):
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
    reserve = [1600] if reserve_whole else []
    if not reinvest.fits(cell,[900,900]+reserve,3+len(reserve)):
        return
    selected, evidence = carry(order,observations,put), {}
    results = []
    for repeat in (False,True):
        # Reserve before either retry. The two existing commissions see G1
        # alone. Neither receives the losing code, an inferred cause or a fix.
        checkpoint = getattr(cell,"before_renew",None)
        if (repeat and reserve_whole and (checkpoint or cell.style in ("jointduty","wholeduty"))
                and cell.totals["calls"]==2 and reinvest.fits(cell,[1600]*3,4)):
            from . import folding, reframe
            facts = reconsideration(order,results,cell.totals["output_tokens"])
            msg = reframe.reconsider(order,{"observed":[]},"concise") if facts else None
            if msg:
                if checkpoint:
                    checkpoint(evidence,facts)
                if cell.style in ("jointduty","wholeduty"):
                    ref = put("duty-replan",dict(slot=3,evidence=facts,action=cell.style),
                              *evidence.values())
                    if cell.style=="jointduty":
                        answer = infer("draft","L1",msg,1600)
                        try:
                            integrate(folding.project(order,msg["start"]+answer),"direct",parent=ref)
                        except Halt as exc:
                            if str(exc)!="unusable draft":
                                raise
                            put("discard",dict(reason=str(exc)),ref)
                    # No draft: use the ordinary independent whole commission.
                    return
        # First fill gaps that prevent a check of the linked product.
        queue = sorted(api,key=lambda k:k in selected)
        review = repeat and cell.style in ("viable","earlyanchor") and reserve_whole
        if review and selected.keys()==api.keys():
            pending = [k for k in api if len(selected[k]["passed"])<len(api[k]["tests"])]
            # A whole-product check can already identify the one remaining
            # responsibility. Keep room for a local attempt and its fallback.
            if len(pending)==1 and reinvest.fits(cell,[1600,1600],3):
                put("duty-review",dict(action="assemble",pending=pending,
                    slot=cell.totals["calls"]+1),*(selected[k]["ref"] for k in api))
                break
        for index,name in enumerate(queue):
            prior = selected.get(name)
            a = api[name]
            if prior and len(prior["passed"])==len(a["tests"]):
                continue
            if not reinvest.fits(cell,[900]+reserve,2+len(reserve)):
                break
            if repeat and name in evidence and cell.style in ("linkwork","adaptwork"):
                result = redirect(cell,order,api,selected,evidence,name,reserve,put,
                                  integrate,infer,dispatch)
                if result is True:
                    return
                if result is None:
                    break
            position = BRIEFING if repeat and cell.style!="unitfirst" else ""
            msg = commission(order,name,position)
            if len(msg["text"].encode())>6100:
                continue
            if review and (missing:=[k for k in queue[:index] if k not in selected]):
                # The last chance to obtain a prerequisite has passed. A
                # standalone result for this role could no longer be linked.
                put("duty-review",dict(action="whole",missing=missing,
                    slot=cell.totals["calls"]+1),*evidence.values())
                break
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
            results.append(dict(target=name,slot=slot,source=source,
                                screen=check,passed=passed,retained=take))
            result = put("duty-result",results[-1],source)
            evidence[name] = result
            if take:
                selected[name] = dict(body=body,passed=passed,ref=result)
    if selected.keys()!=api.keys() or not reinvest.fits(cell,[],1):
        put("assembly-deferred",dict(available=list(selected),last=evidence))
        return selected
    refs = {k:selected[k]["ref"] for k in api}
    text = "\n".join(selected[k]["body"] for k in api)
    parent = put("duty-assembly",dict(route="assemble",parts=refs,product=version(text)),*refs.values())
    try:
        integrate(text,"assemble",parent=parent)
    except Halt as exc:
        if str(exc)!="unusable draft":
            raise
        put("discard",dict(reason=str(exc)),parent)


def rejoin(cell,order,held,drafts,put,integrate,limit):
    """One deferred standalone duty may now have an observable recipient."""
    from . import salvage,session
    if len(held)!=1 or len(order["api"])!=2:
        return
    name,part = next(iter(held.items()))
    tests = next(a["tests"] for a in order["api"] if a["name"]==name)
    d = drafts[-1]
    live = d["selected"]==d["number"]
    if (part["passed"]!=list(range(1,len(tests)+1))
            or [r["plan"]["route"] for r in drafts] not in (["direct"],["direct","reclaim"])
            or not salvage.observed(d) or pool.complete(d)
            or set(d["units"])!={a["name"] for a in order["api"]}
            or any(span["uses"] for span in d["trace"]["calls"].values())
            or d["units"][name]==part["body"] or not live and drafts[0]["units"]):
        return
    pending = session.allowance(cell)["calls"]
    if pending!=1 or len(drafts)+2>limit or not reinvest.fits(cell,[1600],2):
        return
    if hasattr(cell,"before_use"):
        cell.before_use(drafts)
    ref = put("return-duty",dict(target=name,unit=version(part["body"]),recipient=d["number"],
              provisional=not live),part["ref"],d["decision"])
    # A rejected recovery is a workpiece only. Keep the ordinary incumbent.
    integrate(part["body"],cell.mode if live else "side",name,parent=ref,
              material=None if live else d)
