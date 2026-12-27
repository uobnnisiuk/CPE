"""Audit the common production prefix and the new use-to-replacement path after sealing."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from study_workshop import ordered, report as workshop


def receipts(root, mode, key):
    with ZipFile(root/(mode+".zip")) as z:
        order=decode(z.read(key+"/input.json"))
        path=key+"/runs/job/"
        data=decode(z.read(path+"g3.json"))["material"]
        calls=[e["details"] for e in map(decode,z.read(path+"events.jsonl").splitlines())
               if e["event"]=="Inference"]
    return order,data,calls


def trace(order,data,calls,grades):
    if not data:
        return [],[]
    graph=Lineage(**data["trial_graph"])
    graph.check()
    def passed(d):
        g=grades["trial"+str(d["number"])]
        require(g["product"]==digest(d["text"].encode()),"draft drift")
        return g["passed"]
    checks,edits=[],[]
    seen=set()
    for node in ordered(graph):
        kind,r=node["kind"],node["value"]
        if kind=="use":
            d=data["attempts"][r["number"]-1]
            require(r["request"]==version(order) and r["text"]==version(d["text"]) and
                    d["candidate"] in node["parents"] and r["text"] not in seen,"not current")
            seen.add(r["text"])
            checks.append(dict(ref=version(node),number=d["number"],observation=r["judgement"],
                               accepted_after_seal=passed(d),remaining=r["remaining"]))
        if kind in ("replacement","passages"):
            decision=graph.get(r["estimate"])["value"]
            old=data["attempts"][decision["number"]-1]
            new,=(d for d in data["attempts"] if version(node) in graph.get(d["candidate"])["parents"])
            saved=data["attempts"][new["selected"]-1]
            call=calls[new["calls"]-1]
            from cpe.studio import use
            raw = call["response"]["text"]
            rebuilt = use.apply(order,old["text"],raw) if kind=="passages" else content(raw,order)
            action = decision["judgement"]["action"]
            require((action=="replace" or (action=="patch" and kind=="passages"))
                    and r["base"]==version(old["text"])
                    and call["node"]=="fresh" and version(call["message"])==r["message"]
                    and version(call["response"]["text"])==r["answer"]
                    and rebuilt==new["text"]
                    and version(new["text"])==r["product"],"changed replacement")
            edits.append(dict(estimate=r["estimate"],base=old["number"],candidate=new["number"],
                              selected=saved["number"],before=passed(old),produced=passed(new),
                              after=passed(saved),same=old["text"]==saved["text"]))
    return checks,edits


def report():
    root=Path("records/e132")
    results=decode(read(root/"results.json"))
    batch=workshop("e132")
    require(encode(batch)==read(root/"workshop.json"),"changed statistics")
    counts={m:Counter() for m in ("carry","outcome")}
    rows={}
    for key,item in batch["orders"].items():
        a,_,control=receipts(root,"carry",key)
        b,data,calls=receipts(root,"outcome",key)
        require(a==b,"different input")
        def signature(call):
            return version({k:v for k,v in call.items() if k!="elapsed_ns"})
        pos=next((i for i,c in enumerate(calls) if c["node"]=="use"),len(calls))
        same=list(map(signature,control[:pos]))==list(map(signature,calls[:pos]))
        checks,edits=trace(b,data,calls,results["arms"]["outcome"][key]["grades"])
        rows[key]=dict(same_first=item["same_first"],prefix_equal=same,prefix=pos,
                       nodes=[c["node"] for c in calls[:pos]],assessments=checks,edits=edits,
                       arms=item["arms"],outcome=item["outcome"])
        for m,arm in item["arms"].items():
            counts[m].update({k:arm[k] for k in
                             ("calls","tools","total_tokens","elapsed_ns","interventions","versions")})
            counts[m].update(delivered=int(arm["shipped"]),ever=int(bool(arm["qualified"])))
    extra,lost=[],[]
    for key,row in rows.items():
        ctrl,variant=(row["arms"][m] for m in ("carry","outcome"))
        if row["same_first"] and row["prefix_equal"] and ctrl["initial"] is False and not ctrl["shipped"] and variant["shipped"]:
            extra.append(key)
        if (ctrl["shipped"] or variant["initial"]) and not variant["shipped"]:
            lost.append(key)
    return dict(orders=rows,resources=counts,added=extra,lost=lost)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
