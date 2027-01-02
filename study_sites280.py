"""Census of public evidence before the next call. No evaluation or new proposals."""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import encode, require, version
from cpe.studio import branching, construct, pool, salvage
from cpe.studio.work import content
from study_flow270 import flow
from study_guard278 import starts
from study_outcome import receipts
from study_paths274 import charge
from study_signals276 import opening


def panel():
    yield from starts()
    for key in ("q1","q2"):
        yield "e279-"+key+"-71",Path("records/e279"),key,"baseretunea",71


def budget(d,calls,limits):
    n = d["calls"]
    spent = charge(calls[:n])
    spent["tools"] = d["tools"]
    left = dict(calls=limits["calls"]-n,tools_excluding_QA=limits["tools"]-d["tools"]-1,
                output=limits["output"]-spent["output_tokens"],
                tokens=limits["tokens"]-spent["input_tokens"]-spent["output_tokens"])
    return dict(spent=spent,remaining=left)


def room(left,tools):
    # One 1600-token commission, plus whole-product checks including a prior splice if needed.
    return (left["calls"]>=1 and left["tools_excluding_QA"]>=tools and
            left["tokens"]>=8192 and left["output"]>=1600)


def observation(order,d):
    view = branching.trace(order,d["screen"])
    require(view==d["trace"],"not this public observation")
    cases = {a["name"]:{} for a in order["api"]}
    for r in view["conditions"]:
        v = r["result"]
        kind = (v if v in ("passed","unobserved") else "exception" if " raised=" in v else
                "null" if v.endswith(" actual=None") else "returned mismatch" if " actual=" in v
                else "other failure")
        cases[r["name"]][str(r["case"])] = kind
    observed = salvage.observed(d)
    closed = set(view["calls"])==cases.keys() and all(not x["uses"] for x in view["calls"].values())
    return dict(number=d["number"],route=d["plan"]["route"],selected=d["selected"],
                candidate=d["candidate"],cases=cases,complete=sorted(pool.complete(d)),
                fully_observed=observed,separate_definitions=closed,
                issue=None if observed else d["screen"]["errors"][:1])


def assembly(order,d,first):
    if not first["fully_observed"]:
        return "assembly unobserved",None
    if d["screen"]["verdict"]=="Pass":
        return "assembly passed",None
    task = construct.frontier(order,d)
    if len(first["complete"])!=1:
        return "neither report passed",None
    if not task or not first["separate_definitions"] or len(task[2])!=1:
        return "dependent reports",None
    name,_,[peer] = task
    cases = first["cases"][name]
    if "returned mismatch" not in cases.values():
        return "no non-null value mismatch",None
    if not room(first["remaining"],1):
        return "no local budget",None
    return "observed local mismatch",dict(target=name,keep=peer,slot=d["calls"]+1,
            passed=sum(v=="passed" for v in cases.values()),
            mismatches=[int(i) for i,v in cases.items() if v=="returned mismatch"])


def direct(order,book,roles,opening_full,site):
    name_set = {a["name"] for a in order["api"]}
    full = [r for r in roles if r["full"] and r["held"]]
    if not opening_full:
        return ("only repeat passed" if full else "no passing duty"),None
    part, = full
    name = part["name"]
    other, = name_set-{name}
    require(part["slot"]<=2 and [name]==opening_full and not part["joined"],"not an early duty")
    nodes = book["trial_graph"]["nodes"]
    value = nodes[part["ref"]]["value"]
    source = nodes[value["source"]]["value"]["source"]
    api = next(a for a in order["api"] if a["name"]==name)
    layout = value["screen"]["layout"]
    unit = branching.files(content(source,dict(order,api=[api])),layout)[name]
    require(set(layout)=={name} and not layout[name]["uses"] and
            value["screen"]["verdict"]=="Pass","not a closed duty")
    if not site["fully_observed"]:
        return "no observable recipient",None
    if not site["separate_definitions"]:
        return "connected recipient",None
    target = book["attempts"][site["number"]-1]
    if site["complete"] or unit==target["units"][name]:
        return "no two-report deficit",None
    if not room(site["remaining"],2):
        return "no splice and local budget",None
    return "possible return to "+site["route"],dict(duty=name,source=value["source"],
            unit=version(unit),target=other,slot=target["calls"]+1,
            recipient=target["candidate"],installed=target["selected"]==target["number"])


def inspect(root,key,mode,seed,setup):
    early = opening(root,key,mode,seed,setup)
    order,book,calls = receipts(root,mode,key)
    course = flow(order,book,calls)
    roles = course["roles"]
    require([r["ref"] for r in roles[:2]]==[d["result"] for d in early["duties"]],
            "different initial duties")
    initial = [r["name"] for r in roles[:2] if r["full"]]
    first = book["attempts"][0]
    n = first["calls"]
    require(n==len(roles) if course["assembly"] else n==len(roles)+1,
            "unexpected first production")
    row = dict(seed=seed,mode=mode,g1=early["g1"],opening_full=initial,
               duties=[dict(name=r["name"],slot=r["slot"],ref=r["ref"],passed=r["passed"],
                            held=r["held"],joined=r["joined"]) for r in roles])
    def describe(d):
        return dict(observation(order,d),**budget(d,calls,setup["limits"]))
    row["first"] = site = describe(first)
    # A deterministic recovery performed before the next call is visible,
    # even when retention keeps the rejected draft as the active version.
    drafts = book["attempts"]
    if (not site["fully_observed"] and len(drafts)>1 and drafts[1]["calls"]==n
            and drafts[1]["plan"]["route"]=="reclaim"):
        row["recovery"] = describe(drafts[1])
    if course["assembly"]:
        require(first["plan"]["route"]=="assemble","assembly route")
        reason,proposal = assembly(order,first,site)
    else:
        require(first["plan"]["route"]=="direct","direct route")
        reason,proposal = direct(order,book,roles,initial,row.get("recovery",site))
    row.update(reason=reason,opportunity=proposal)
    # Recorded comparison only. No later outcomes inform opportunity detection.
    if len(calls)>n:
        c = calls[n]
        row["actual_next"] = dict(slot=n+1,seed=c["seed"],node=c["node"],
                                  start=c["message"].get("start"),limit=c["maximum"],
                                  message=version(c["message"]))
    return row


def study():
    setup = {}
    rows = {tag:inspect(root,key,mode,seed,setup) for tag,root,key,mode,seed in panel()}
    require(len(rows)==39 and setup["limits"]["context"]==8192,"different census")
    return dict(setup=setup,counts=Counter(r["reason"] for r in rows.values()),
                opportunities=[k for k,r in rows.items() if r["opportunity"]],starts=rows)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
