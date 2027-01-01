"""Audit the handoff after sealing. Never infer what an untested producer computes."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import folding
from cpe.studio.lineage import Lineage
from study_duties251 import report
from study_outcome import receipts
from study_regroup253 import track
from study_workshop import ordered

STYLES = ("baseunit","basealone","basereclaim","basepairwork","basereceiver")


def inspect(mode,order,book,calls):
    trace = track(mode,order,book,calls)
    if not book:
        return trace
    drafts = book["attempts"]
    handoffs = [n["value"] for n in ordered(Lineage(**book["trial_graph"])) if n["kind"]=="handover"]
    require(len(handoffs)<=1 and (not handoffs or mode[:-1]=="basereceiver"),"assignment")
    trace["observations"] = [[r["result"] for r in d["trace"]["conditions"]] for d in drafts]
    trace["handover"] = handoffs
    for event in trace["decisions"]:
        if event["kind"]!="regroup" or "candidate" not in event:
            continue
        d = drafts[event["candidate"]-1]
        call = calls[event["plan"]["slot"]-1]
        body = call["message"]["start"]+call["response"]["text"]
        # Also ask whether the *control* had observable evidence. No execution here.
        change = folding.delivery(order,body,d)
        event.update(producer=version(body),possible=change[0] if change else None)
        if handoffs:
            h, = handoffs
            require(change and h["inputs"]==[d["number"]] and h["edit"]==change[0],"origin")
            after, = [r for r in drafts if r["plan"]["route"]=="handover"]
            require(after["text"]==change[1] and after["calls"]==d["calls"]
                    and d["units"]["part_1"]==after["units"]["part_1"],"different computation")
            event.update(connected=after["number"])
    require(len(handoffs)==sum("connected" in e for e in trace["decisions"]),"detached connection")
    return trace


def audit(root):
    values = {}
    for mode,orders in decode(read(root/"results.json"))["arms"].items():
        values[mode] = {}
        for k in orders:
            row = inspect(mode,*receipts(root,mode,k))
            if mode[:-1]=="basereceiver":
                def issued(name):
                    return [version({field:c[field] for field in
                            ("operation","device","maximum","message","seed","state","response")})
                            for c in receipts(root,name,k)[2]]
                control,trial = issued("basepairwork"+mode[-1]),issued(mode)
                prefix = next((i for i,(a,b) in enumerate(zip(control,trial)) if a!=b),
                              min(len(control),len(trial)))
                row["paired_calls"] = dict(control=len(control),trial=len(trial),identical=prefix)
            values[mode][k] = row
    return values


if __name__=="__main__":
    action,*args = sys.argv[1:]
    require(action in ("audit","report"),"action")
    paths = list(map(Path,args))
    sys.stdout.buffer.write(encode(audit(*paths) if action=="audit" else report(*paths,styles=STYLES)))
