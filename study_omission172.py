"""Audit single-operation interventions after sealing. Never feed results into production."""
from itertools import islice
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import branching
from cpe.studio.interventions import omissions
from cpe.studio.lineage import Lineage
from cpe.studio.runtime import allocation
from cpe.studio.work import content
from studio_evidence import criteria, snapshot
from study_movement153 import outcomes
from study_outcome import receipts


def prior(private):
    root = Path("records/e170")
    order, material, _ = receipts(root,"recombine","u1")
    subject = material["attempts"][15]
    require(subject["number"]==subject["selected"]==16 and subject["plan"]["route"]=="partial",
            "not the retained partial application")
    public = {a["name"]:a["tests"] for a in order["api"]}
    before = outcomes(order,subject["text"],public)
    require(before==set(subject["trace"]["passed"]),"public drift")
    selected, tried = subject["text"], []
    for edit,text in omissions(order,subject):
        after = outcomes(order,text,public)
        tried.append(dict(edit=edit,product=digest(text.encode()),
                          passed=None if after is None else sorted(after)))
        if after is not None and after>before:
            selected = text
            break
    # Same frozen production stream, with the proposal examined in isolation.
    other, control, _ = receipts(root,"renewlong","u1")
    originals = [x for x in material["attempts"] if x["plan"]["route"]!="partial"]
    independent = control["attempts"]
    require(other==order and len(independent)==16 and
            [d["text"] for d in independent]==[d["text"] for d in originals],
            "mixed proposal streams")
    rows = []
    for item in independent:
        start = set(item["trace"]["passed"])
        require(outcomes(order,item["text"],public)==start,"baseline drift")
        moves = []
        chosen = item["text"]
        for change,body in islice(omissions(order,item),3):
            seen = outcomes(order,body,public)
            moves.append(dict(edit=change,public=None if seen is None else sorted(seen),
                              product=digest(body.encode())))
            if seen is not None and seen>start:
                chosen = body
                break
        rows.append(dict(call=item["calls"],before=sorted(start),tried=moves,
                         selected=digest(chosen.encode()),text=chosen))
    require(subject["units"]["pass_rates"]==independent[3]["units"]["pass_rates"],
            "different starting updates")
    from cpe.studio import instruments
    def rate(text):
        trace = branching.trace(order,instruments.incident(order,text))
        return branching.files(text,trace["calls"])["pass_rates"]
    require(selected!=subject["text"] and rate(rows[3]["text"])==rate(selected),
            "different interventions")
    # Only now open the archived independent comparison. No new delivery.
    source = Path("examples/e170")
    requests = {r["key"]:read(source/(r["key"]+".json"))
                for r in decode(read(source/"manifest.json"))["orders"]}
    require(order==decode(requests["u1"]),"order drift")
    tests = decode(snapshot(private/"e170/exam",criteria(source,requests))["u1.exam.json"])
    a,b = (outcomes(order,text,tests) for text in [subject["text"],selected])
    for row,item in zip(rows,independent,strict=True):
        left = outcomes(order,item["text"],tests)
        right = outcomes(order,row.pop("text"),tests)
        row["independent"] = (None if None in (left,right) else
            dict(before=len(left),after=len(right),lost=len(left-right),gained=len(right-left)))
    require(None not in (a,b),"unobserved subject")
    return dict(controls=rows,base=digest(subject["text"].encode()),public=sorted(before),tried=tried,
                selected=digest(selected.encode()),cases=sum(map(len,tests.values())),
                before=len(a),after=len(b),lost=len(a-b),gained=len(b-a))


def audit(mode,key,grades):
    order,material,calls = receipts(Path("records/e172"),mode,key)
    if not material:
        return calls,None
    graph = Lineage(**material["trial_graph"])
    graph.check()
    rows = []
    active = None
    used = set()
    variants = iter(())
    for n,draft in enumerate(material["attempts"],1):
        require(draft["number"]==n and draft["base"]==(active["number"] if active else None)
                and grades["trial"+str(n)]["product"]==digest(draft["text"].encode()),"product drift")
        view = branching.trace(order,draft["screen"])
        require(view==draft["trace"] and branching.files(draft["text"],view["calls"])==draft["units"]
                and draft["repeat"]==any(d["text"]==draft["text"] for d in material["attempts"][:n-1])
                and draft["tools"]==n,"trace drift")
        proposal,retention = (graph.get(draft[field]) for field in ("candidate","decision"))
        require(proposal["kind"]=="candidate" and proposal["value"]==dict(
                    number=n,text=version(draft["text"]),plan=draft["plan"])
                and retention["kind"]=="retention" and retention["value"]==dict(selected=draft["selected"])
                and draft["candidate"] in retention["parents"],"decision drift")
        before = set(active["trace"]["passed"]) if active else set()
        after = set(draft["trace"]["passed"])
        require(draft["added"]==sorted(after-before) and draft["lost"]==sorted(before-after),
                "witness drift")
        accepted = n==draft["selected"]
        if draft["plan"]["route"]=="omission":
            require(mode=="omittrial" and draft["calls"]==subject["calls"]
                    and active["screen"]["verdict"]!="Pass" and not subject["repeat"]
                    and all(r["result"]!="unobserved" for r in subject["trace"]["conditions"]),
                    "invalid origin")
            ref = graph.get(draft["candidate"])["parents"][0]
            edge = graph.get(ref)
            used.add(ref)
            edit,text = next(variants)
            require(edge["kind"]=="omission" and edge["value"]==dict(
                        source=subject["candidate"],active=active["candidate"],**edit)
                    and {active["decision"],subject["decision"]}<=set(edge["parents"])
                    and draft["text"]==text,"unbound omission")
            observed = all(r["result"]!="unobserved" for r in draft["trace"]["conditions"])
            require(accepted==bool(after>before and draft["units"] and observed),"wrong retention")
            if accepted:
                variants = iter(())
            proposed = set(subject["trace"]["passed"])
            rows[-1]["trials"].append(dict(number=n,**edit,observed=observed,selected=accepted,
                gained_over_active=sorted(after-before) if observed else None,
                lost_from_active=sorted(before-after) if observed else None,
                gained_over_source=sorted(after-proposed) if observed else None,
                lost_from_source=sorted(proposed-after) if observed else None,passed=sorted(after)))
        else:
            require(next(variants,None) is None,"omission skipped")
            require(accepted==(not before-after),"ordinary selection drift")
            subject = draft
            call = calls[subject["calls"]-1]
            require(content(call["response"]["text"],order)==subject["text"],"inference mismatch")
            left = 5-sum(c["state"]=="ok" for c in calls[:draft["calls"]])
            require(0<=left<=4,"independent proposal count")
            live = material["attempts"][draft["selected"]-1]
            variants = iter(())
            if (mode=="omittrial" and live["screen"]["verdict"]!="Pass"
                    and not draft["repeat"]
                    and all(r["result"]!="unobserved" for r in draft["trace"]["conditions"])):
                count = (allocation(mode)["tools"]-1-draft["tools"]-left)//(left+1)
                variants = iter([e for e in islice(omissions(order,draft),max(0,count))
                                 if e[1]!=live["text"]])
            rows.append(dict(subject=n,seed=call["seed"],passed=sorted(after),
                             base=draft["base"],selected=draft["selected"],trials=[]))
        if accepted:
            active = draft
        require(active["number"]==draft["selected"],"unexpected retention")
    require(next(variants,None) is None,"incomplete omission series")
    require(used=={k for k,v in graph.nodes.items() if v["kind"]=="omission"},"orphan omission")
    require(active["text"]==material["current"],"final mismatch")
    return calls,dict(proposals=rows,final=active["number"],passed=active["trace"]["passed"])


def report():
    results = decode(read(Path("records/e172/results.json")))
    names = ["retrywhole","omittrial"]
    require(set(names)==results["arms"].keys() and allocation(names[0])==allocation(names[1]),
            "different settings")
    rows = {}
    for key in results["arms"][names[0]]:
        pair,streams = {},[]
        for mode in names:
            calls,pair[mode] = audit(mode,key,results["arms"][mode][key]["grades"])
            streams.append(calls)
        shared = [dict(seed=x["seed"]==y["seed"],prompt=x["message"]==y["message"],
                       output=x["state"]==y["state"]=="ok" and
                              x["response"]["text"]==y["response"]["text"])
                  for x,y in zip(*streams)]
        rows[key] = dict(arms=pair,shared=shared)
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(prior(Path(sys.argv[1])) if len(sys.argv)>1 else report()))
