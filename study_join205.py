"""Compare the complete production prefixes and replay the deterministic tail.

Run after studio_evidence verification. No private tests or model calls. A
difference between arms is an observation. An inconsistent receipt is an error.
"""
from itertools import zip_longest
from pathlib import Path
import sys

from cpe.plant import digest, encode, require, version
from cpe.studio import branching, salvage
from study_outcome import receipts
import study_preparation193 as baseline
from study_workshop import Lineage, ordered


def inference(call):
    reply = call.get("response")
    return dict(node=call["node"],request=version(call["message"]),seed=call["seed"],
                maximum=call.get("maximum"),state=call["state"],fault=call.get("fault"),
                prompt=reply.get("prompt") if reply else None,
                text=version(reply["text"]) if reply else None,
                response=version(reply) if reply else None)


def binding(root,mode,key):
    order,book,calls = receipts(root,mode,key)
    result = dict(inferences=list(map(inference,calls)),prefix=None,salvage=None)
    if not book:
        return result
    graph = Lineage(**book["trial_graph"])
    graph.check()
    nodes = list(ordered(graph))
    marks = [n for n in nodes if n["kind"]=="salvage"]
    scopes = [n["value"] for n in nodes if n["kind"]=="scope"]
    retries = [c for c in calls if c["node"]=="retry" and c["state"]=="ok"]
    for scope,call in zip(scopes,retries,strict=True):
        require(scope["message"]==version(call["message"])
                and scope["response"]==version(call["response"]["text"]),"repair receipt drift")

    # Restore source order. The archived map alone is in canonical key order.
    drafts = []
    for d in book["attempts"]:
        trace = branching.trace(order,d["screen"])
        units = branching.files(d["text"],trace["calls"])
        require(units==d["units"] and trace==d["trace"],"draft observations drift")
        drafts.append(dict(d,units=units))
    n = len(drafts)-len(marks)
    require(1<=n and len(marks)<=(3 if mode[4:-1] in ("join","weave","bridge","span","block") else 0)
            and all(d["plan"]["route"] in ("direct","isolateunit") for d in drafts[:n]),
            "ordinary prefix coverage")
    result["prefix"] = [dict(product=digest(d["text"].encode()),draft=version(d),
                             public=version(d["screen"]),selected=d["selected"]) for d in drafts[:n]]
    result["before"] = drafts[n-1]["selected"]
    result["salvage"] = []
    for pos,(node,draft) in enumerate(zip(marks,drafts[n:],strict=True),n):
        choice = next(salvage.options(order,drafts[:pos],weave=mode[4:-1]=="weave",
                                      bridge=mode[4:-1]=="bridge",span=mode[4:-1]=="span",block=mode[4:-1]=="block"),None)
        require(choice is not None and choice==(node["value"],draft["text"]),"salvage choice drift")
        plan,_ = choice
        active = drafts[plan["active"]-1]
        parents = [drafts[i-1]["decision"] for i in [plan["active"],*plan["inputs"]]]
        candidate = graph.get(draft["candidate"])
        require(set(parents)<=set(node["parents"]) and candidate["parents"]==[version(node)]
                and draft["plan"]["route"]=="salvage" and draft["base"]==active["number"]
                and draft["number"]==pos+1 and draft["calls"]==len(calls)
                and draft["tools"]==drafts[pos-1]["tools"]+1,"salvage lineage or charge")
        was = set(active["trace"]["passed"])
        now = set(draft["trace"]["passed"])
        keep = salvage.observed(draft) and now>was
        require(draft["selected"]==(pos+1 if keep else plan["active"])
                and sorted(now-was)==draft["added"] and sorted(was-now)==draft["lost"],
                "salvage retention drift")
        result["salvage"].append(dict(plan=plan,step=pos+1,kept=keep,
            calls=draft["calls"],tools=draft["tools"],added=draft["added"],lost=draft["lost"],
            public=draft["screen"]["verdict"],cases=sorted(now),observed=salvage.observed(draft)))
    return result


def differences(a,b):
    if a is None or b is None:
        return None
    mismatch = []
    for i,(x,y) in enumerate(zip_longest(a,b),1):
        if x!=y:
            fields = ["missing_unit"] if x is None else ["missing_join"] if y is None else [
                k for k in x if x[k]!=y[k]]
            mismatch.append(dict(index=i,fields=fields))
    return mismatch


def contrast(unit,join):
    left,right = unit["binding"],join["binding"]
    calls = differences(left["inferences"],right["inferences"])
    drafts = differences(left["prefix"],right["prefix"])
    matched = calls==[] and drafts==[]
    delta = {k:join["resources"][k]-unit["resources"][k]
             for k in ("calls","tools","operations","tokens","wall_ns","cpu_ns")}
    comparison = dict(inference_differences=calls,draft_differences=drafts,
                      matched_prefix=matched,resource_delta=delta)
    if right["prefix"] is None:
        return comparison
    history = join["trials"]
    first = next((r["step"] for r in history if r["passed"]),None)
    for edit in right["salvage"]:
        step = edit["step"]
        involved = edit["plan"]["inputs"]
        edit.update(passed=history[step-1]["passed"],first_pass=step==first,
                    inputs_passed=[history[i-1]["passed"] for i in involved],
                    delivered=step==join["selected"] and join["delivered"])
    later = join["selected"]>len(right["prefix"])
    return dict(comparison,first_pass=first,before_passed=history[right["before"]-1]["passed"],
                first_pass_in_salvage=bool(first and first>len(right["prefix"])),
                delivered_from_salvage=later and join["delivered"],
                matched_added_delivery=matched and later and join["delivered"] and not unit["delivered"])


def report(root):
    result = baseline.report(root,styles=("unit","join"),
        modes=["baseunita","basejoina","basejoinb","baseunitb"],
        keys=["q1","q2","q3"],pairs=(("unit","join"),),bind=binding)
    for order in result["orders"].values():
        for suffix,seed in baseline.SEEDS.items():
            unit,join = (order["arms"][mode+suffix] for mode in ("baseunit","basejoin"))
            order["pairs"][str(seed)]["unit-join"].update(contrast(unit,join))
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]))))
