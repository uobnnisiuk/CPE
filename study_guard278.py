"""Check the first assembly before considering any replay. Public histories only."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import construct, runtime, salvage, shape
from study_outcome import receipts
from study_preservation229 import replay
from study_signals276 import panel
from study_start276 import assembled


def starts():
    yield from panel()
    for key in ("q1","q2"):
        yield "e277-"+key+"-71",Path("records/e277"),key,"baseretunea",71


def reason(order,first,point):
    if first["plan"]["route"]!="assemble":
        return "no assembly"
    if not salvage.observed(first):
        return "assembly not fully observed"
    if first["screen"]["verdict"]=="Pass":
        return "assembly passed public checks"
    task = construct.frontier(order,first)
    if not task or len(task[2])!=1:
        return "no unaffected passing peer"
    name,_,[peer] = task
    layout = first["trace"]["calls"]
    if set(layout)!={name,peer} or any(x["uses"] for x in layout.values()):
        return "connected implementation"
    if not any(r["name"]==name and r["result"]=="passed" for r in first["trace"]["conditions"]):
        return "target passed no case"
    if not shape.lost_distinction(order,first):
        return "no qualifying equal result"
    if not shape.representation(order,first):
        return "commission unavailable"
    return "eligible" if point else "insufficient resources"


def study():
    branches, unchanged = {}, {}
    reasons, totals = Counter(), Counter()
    for tag,root,key,mode,seed in starts():
        target = "baseviewduty"+mode[-1]
        raw = read(Path("examples",root.name,key+".json"))
        with ZipFile(root/(mode+".zip")) as z:
            cfg = decode(z.read(key+"/runs/job/objective.json"))
            require(z.read(key+"/input.json")==raw and cfg["mode"]==mode and
                    cfg["installation"]==runtime.adapter(target).profile and
                    cfg["limits"]==runtime.allocation(target) and
                    cfg["seed"]==seed==runtime.OPERATING[target][2],"different contract")
        order,book,calls = receipts(root,mode,key)
        first = book["attempts"][0]
        point = assembled(root,mode,key)
        why = reason(order,first,point)
        require((why=="eligible")==bool(point),"opportunity mismatch")
        reasons[why] += 1
        if point:
            branches[tag] = dict(proof=shape.lost_distinction(order,first),
                                 slot=first["calls"]+1,state=point["state"])
            continue
        candidate,record = replay(raw,target,calls)
        require(not record["omitted"] and len(calls)==len(record["matched"]) and
                len(calls)==record["costs"]["calls"],"different commissions")
        require(candidate==book and not any(n["kind"]=="distinction" for n in
                candidate["trial_graph"]["nodes"].values()),"changed evidence, retention or product")
        totals.update(record["costs"])
        unchanged[tag] = dict(reason=why,target=target,costs=record["costs"],
                              commissions=version(record["matched"]),material=version(book),
                              selections=[a["selected"] for a in book["attempts"]],
                              current=digest(book["current"].encode()))
    require(len(branches)+len(unchanged)==37,"panel drift")
    return dict(reasons=reasons,branches=branches,unchanged=unchanged,replayed=dict(totals))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
