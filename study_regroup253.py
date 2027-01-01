"""Post-seal report. Bind the observations to the next commission, not to an oracle."""
from pathlib import Path
import sys

from cpe.plant import Halt,decode,encode,read,require,version
from cpe.studio import folding,pool,reframe,runtime,salvage
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from study_duties251 import report
from study_outcome import receipts
from study_workshop import ordered

STYLES = ("baseunit","basealone","basereclaim","baseifblocked","baseregroup","basepairwork")


def mark(d):
    return dict(step=d["number"],route=d["plan"]["route"],selected=d["selected"],
                observed=salvage.observed(d),complete=sorted(pool.complete(d)),
                unobserved=[r["id"] for r in d["trace"]["conditions"] if r["result"]=="unobserved"],
                passed=d["trace"]["passed"],product=version(d["text"]))


def track(mode,order,book,calls):
    _,style,start = runtime.OPERATING[mode]
    if not book:
        return dict(unavailable=True)
    graph = Lineage(**book["trial_graph"])
    graph.check()
    drafts = book["attempts"]
    timeline = list(ordered(graph))
    profile = [dict(mark(d),pair=reframe.shared_case(order,d)) for d in drafts]
    row = dict(drafts=profile,decisions=[])
    completed = 0
    for index,node in enumerate(timeline):
        kind,p = node["kind"],node["value"]
        if kind=="retention":
            completed += 1
        if kind!="regroup" and not (kind=="opportunity" and "retry" in p):
            continue
        require(style in ("regroup","pairwork","receiver","cohere","concise","adaptwork") and completed>0,"outside experiment")
        live = drafts[drafts[completed-1]["selected"]-1]
        require(live["number"]==p["active"] and live["decision"] in node["parents"],
                "active retention")
        change = dict(kind=kind,after=completed,plan=p)
        row["decisions"].append(change)
        if kind=="opportunity":
            seen = [d for d in drafts[:completed] if salvage.observed(d)]
            require(not live["units"] and all(d["decision"] in node["parents"] for d in seen)
                    and p["observed"]==[d["number"] for d in seen]
                    and p["supported"]==[d["number"] for d in seen if d["trace"]["passed"]],
                    "missing evidence")
            if p["retry"]:
                slot = drafts[completed-1]["calls"]+1
                require(p["supported"] and calls[slot-1]["node"]=="retry" and
                        calls[slot-1]["message"]==calls[0]["message"],"retry not executed")
                change["slot"] = slot
            continue
        require(set(live["sources"].values())<=set(node["parents"]) and
                p["instead"] in live["units"] and p["evidence"]==reframe.shared_case(order,live),
                "common question")
        slot = p["slot"]
        msg = reframe.reconsider(order,p["evidence"],style)
        c = calls[slot-1]
        paired = style in ("pairwork","receiver","cohere","concise","adaptwork")
        require(p["interface"]==("pair" if paired else "module") and
                c["message"]==msg and version(msg)==p["message"] and c["state"]=="ok"
                and c["node"]=="retry" and c["seed"]==start+slot-1,"commission drift")
        scope,proposal = timeline[index+1:index+3]
        reply = c["response"]["text"]
        require(scope["kind"]=="scope" and version(node) in scope["parents"]
                and scope["value"]["response"]==version(reply) and not scope["value"]["unit"]
                and version(scope) in proposal["parents"],"missing binding")
        try:
            src = folding.project(order,msg["start"]+reply) if paired else reply
            product = content(content(src,order),order)
        except Halt as e:
            require(str(e)=="unusable draft" and proposal["kind"]=="discard","not discarded")
            change.update(unusable=True)
            continue
        d = drafts[completed]
        require(d["calls"]==slot and d["text"]==product and d["candidate"]==version(proposal)
                and d["base"]==p["active"],"proposal not bound")
        change.update(candidate=d["number"],added=d["added"],lost=d["lost"],
                      adopted=d["number"]==d["selected"],
                      retained=d["number"]==drafts[-1]["selected"],
                      uses={k:r["uses"] for k,r in d["trace"]["calls"].items()})
    require(completed==len(drafts) and len({r["kind"] for r in row["decisions"]})
            ==len(row["decisions"]),"incomplete decisions")
    return row


def audit(root):
    return {m:{k:track(m,*receipts(root,m,k)) for k in runs}
            for m,runs in decode(read(root/"results.json"))["arms"].items()}


if __name__=="__main__":
    action,*args = sys.argv[1:]
    require(action in ("audit","report"),"action")
    paths = list(map(Path,args))
    sys.stdout.buffer.write(encode(audit(*paths) if action=="audit" else report(*paths,styles=STYLES)))
