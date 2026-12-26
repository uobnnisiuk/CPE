"""Derive an executable operation from a required result and measured intermediates."""
from graphlib import TopologicalSorter

from ..plant import Halt, version
from . import branching, instruments as io, reinvest, session
from .work import content


def frontier(order, draft):
    """First broken interface in dependency order, excluding its own consumers."""
    trace = draft["trace"]
    layout = trace["calls"]
    api = {a["name"]:a for a in order["api"]}
    broken = {r["name"] for r in trace["conditions"] if r["result"]!="passed"}
    if not layout or not broken or not draft["units"]:
        return None
    dag = TopologicalSorter({k:layout[k]["uses"] for k in sorted(layout)})
    name = next((k for k in dag.static_order() if k in broken),None)
    if name is None:
        return None
    excluded = set(branching.consequences(layout,[name])) | broken
    available = [k for k in api if k in layout and k not in excluded]
    cases = [api[name]["tests"][r["case"]-1] for r in trace["conditions"]
             if r["name"]==name and r["result"]!="passed"]
    return name,cases,available


def operate(cell,order,drafts,current,put,observe,integrate,infer,limit):
    stagnant = 0
    while len(drafts)<limit:
        d = current()
        if d["screen"]["verdict"]=="Pass":
            return "public examples met"
        if not reinvest.fits(cell,[1600],1):
            return "reserve"
        task = frontier(order,d)
        target, samples, receipts = "",[],[]
        # A refused proposal can inform a new design. It is never the baseline.
        if task:
            name, cases, available = task
            case = cases[stagnant%len(cases)]
            for key in [name,*available]:
                if not reinvest.fits(cell,[1600],2):
                    break
                raw, ref = observe({"product.py":d["text"]}, key, case["args"][0],private=True)
                value = raw["value"] if raw["ok"] else None
                samples.append(dict(function=key,measured=raw["ok"],value=value,
                                    error=raw.get("error")))
                receipts.append(ref)
            if stagnant==0:
                target=name
        # Limit the local writer by construction. A changed sibling cannot be installed.
        instruction = dict(route="local",target=target) if target else None
        request = branching.instructions(order,plan=instruction)["text"]
        constraints = dict(failed=[r for r in d["trace"]["conditions"] if r["result"]!="passed"],
                           current_error=d["screen"]["errors"][:2])
        if task:
            constraints.update(target=name,required=case,actual=samples,
                               independent_interfaces=available)
        if drafts[-1] is not d:
            constraints.update(refused=drafts[-1]["screen"]["errors"][:2])
        # The calculation is from the selected product, never the proposed edit.
        observed = put("situation",dict(base=d["candidate"],number=d["number"],
                       proposed=drafts[-1]["number"],selected=drafts[-1]["selected"],
                       failed=constraints,stagnant=stagnant),d["candidate"],*receipts)
        plan = ""
        if task and stagnant<2 and reinvest.fits(cell,[320,1600],1):
            question = ("Starting with the required output, work backwards to the information "
                        "needed to construct it. Derive a general rule from the request. "
                        "On this exact input, compare the required value with the actual "
                        "intermediate results. Which existing operation can supply what you "
                        "need? It may be none. Propose a different implementable design. "
                        "No special cases for tests. Under 95 words.\n"+io.compact(order)+
                        "\nEvidence: "+io.compact(constraints))
            plan = infer("backward","L1",dict(format="text",text=question.replace("<|","< |")),320)
        if not reinvest.fits(cell,[1600],1):
            return "reserve"
        if stagnant<2:
            request += ("\nRequired results and observed values on the same input. "
                        "Public examples do not prove general correctness.\n"+io.compact(constraints)+
                        "\nPossible design, check the assumptions yourself: "+plan)
        else:
            request += ("\nStart over. Derive a general algorithm from what each output must "
                        "mean. Reconsider the representation. Do not copy expected examples.")
        if target:
            request += "\nOnly the function body remains to be completed. No other definitions."
        head = "def "+target+"(xs):\n" if target else ""
        msg = dict(format="python",text=request.replace("<|","< |"),start=head)
        response = infer("construct","L1",msg,1600)
        source = response if head and response.lstrip().startswith(head.rstrip()) else head+response
        link = put("construction",dict(observation=observed,plan=plan,unit=target or None,
                   response=version(response),message=version(msg),reserve=session.allowance(cell)),observed)
        try:
            product = integrate(content(source,order),"construct",target,parent=link)
        except Halt as exc:
            if str(exc)!="unusable draft":
                raise
            put("discard",dict(reason=str(exc)),link)
            stagnant+=1
            continue
        live=current()
        gain = sorted(set(live["trace"]["passed"])-set(d["trace"]["passed"]))
        put("effect",dict(base=d["candidate"],proposal=product["candidate"],
                          active=live["candidate"],gain=gain,
                          changed=live["text"]!=d["text"]),product["decision"],live["candidate"])
        stagnant = 0 if gain else stagnant+1
        if stagnant>=3 and live["screen"]["verdict"]!="Pass":
            return None  # let the ordinary agent try a different operation
    return "version limit"


def replicate(cell, order, current, put, integrate, infer):
    """Matched independent retry. Only the scope of the new production differs."""
    stalled = 0
    for _ in range(4):
        d = current()
        if d["screen"]["verdict"] == "Pass":
            return "public examples met"
        if not reinvest.fits(cell, [1600], 1):
            return "reserve"
        task = frontier(order, d) if cell.mode == "isolateunit" and stalled < 2 else None
        name = task[0] if task else ""
        plan = dict(route="local", target=name) if task else None
        msg = branching.instructions(order, plan=plan)
        head = ""
        if task:
            head = msg["start"] = "def "+name+"(xs):\n"
            msg["text"] += "\nOnly the function body remains to be completed. No other definitions."
        msg["text"] = msg["text"].replace("<|", "< |")
        reply = infer("retry", "L1", msg, 1600)
        ref = put("scope", dict(base=d["candidate"], unit=name or None, stalled=stalled,
                               message=version(msg), response=version(reply)), d["candidate"])
        source = reply if head and reply.lstrip().startswith(head.rstrip()) else head+reply
        try:
            proposal = integrate(content(source, order), cell.mode, name, parent=ref)
        except Halt as exc:
            if str(exc) != "unusable draft":
                raise
            put("discard", dict(reason=str(exc)), ref)
            stalled += 1
            continue
        live = current()
        gain = sorted(set(live["trace"]["passed"])-set(d["trace"]["passed"]))
        put("effect", dict(base=d["candidate"], proposal=proposal["candidate"],
                           active=live["candidate"], gain=gain, changed=live["text"]!=d["text"]),
            proposal["decision"], live["candidate"])
        stalled = 0 if gain else stalled+1
    return "public examples met" if current()["screen"]["verdict"]=="Pass" else "retry limit"
