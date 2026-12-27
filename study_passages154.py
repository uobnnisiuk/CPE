"""Separate lack of a trigger from unsuccessful revision. Offline receipts only."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from study_outcome import trace,receipts
from cpe.studio import links,purpose,use


def scopes(order,data,calls):
    proposals = []
    if not data:
        return proposals
    drafts = data["attempts"]
    for i,call in enumerate(calls,1):
        if call["node"]!="fresh" or call["state"]!="ok":
            continue
        base = next(d for d in reversed(drafts) if d["calls"]<i)
        active = drafts[base["selected"]-1]
        new = next((d for d in drafts if d["calls"]==i),None)
        work = active["text"]
        units = purpose.numbered(order,work)
        raw = call["response"]["text"]
        scoped = call["message"]["format"]=="json"
        event = dict(base=active["number"],passages=len(units),scoped=scoped,
                     proposed=new and new["number"],selected=new and new["selected"])
        if new and scoped:
            require(use.apply(order,work,raw)==new["text"],"range mismatch")
            change = links.read_reply(raw,("first","last","replacement"))
            a,b = int(change["first"]),int(change["last"])
            event.update(first=a,last=b,kept_outside=len(units)-(b-a+1))
        proposals.append(event)
    return proposals


def study(root):
    arms = decode(read(root/"results.json"))["arms"]
    result = {}
    for key in arms["outcome"]:
        common = []
        rows = {}
        for mode in ("outcome","retaintext"):
            order,data,calls = receipts(root,mode,key)
            prior = [c for c in calls if c["node"]=="use" and c.get("state")=="ok"]
            common.append([version({k:v for k,v in c.items() if k!="elapsed_ns"})
                           for c in calls[:calls.index(prior[0])+1 if prior else len(calls)]])
            checks,edits = trace(order,data,calls,arms[mode][key]["grades"])
            rows[mode] = dict(assessments=len(checks),
                 proposed=[(r["observation"] or {}).get("action") for r in checks],
                 edits=edits,scopes=scopes(order,data,calls))
        require(common[0]==common[1],"unmatched initial production or assessment")
        result[key]=dict(common_calls=len(common[0]),arms=rows)
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path("records/e154"))))
