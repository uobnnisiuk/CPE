"""Post-seal only. Trace the separate choices of unit, result and evidence."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import branching,construct,reframe,workshop
from cpe.studio.comparison import SHARING,EXAMPLE
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from study_duties251 import report
from study_outcome import receipts
from study_regroup253 import track
from study_workshop import ordered

STYLES = ("baseunit","basealone","basereclaim","basepairwork","basecohere","baseconcise")


def inspect(mode,order,book,calls):
    trace = track(mode,order,book,calls)
    if not book:
        return trace
    style = mode[4:-1]
    graph = Lineage(**book["trial_graph"])
    graph.check()
    drafts = book["attempts"]
    done = 0
    used = False
    notes,steps = [],[]
    for node in ordered(graph):
        kind,v = node["kind"],node["value"]
        if kind=="retention":
            done += 1
        if kind not in ("synthesis","example"):
            continue
        require(style in SHARING,"wrong route")
        i = v["active"]
        draft = drafts[i-1]
        require(done and drafts[done-1]["selected"]==i and draft["decision"] in node["parents"],
                "not the active version")
        # Serialized dictionaries may be sorted differently from the installed module.
        live = dict(draft,units=branching.files(draft["text"],draft["trace"]["calls"]))
        if kind=="synthesis":
            proposal = drafts[done]
            edit,body = reframe.feed(order,live,construct.frontier(order,live))
            product = content(workshop.combine(live,edit["target"],body),order)
            require(v["inputs"]==[i] and edit==v["edit"]
                    and live["sources"][edit["target"]] in node["parents"] and product==proposal["text"]
                    and v["product"]==version(product) and live["sources"][edit["provider"]] in node["parents"]
                    and version(node) in graph.get(proposal["candidate"])["parents"]
                    and proposal["plan"]["route"]=="synthesis","unbound reuse")
            steps.append(dict(v,selected=proposal["selected"]))
            continue
        index = v["slot"]-1
        target = v["target"]
        call = calls[index]
        require(not used and index>=1 and call["node"]=="retry"
                and construct.frontier(order,live)[0]==target,
                "invalid local choice")
        plain = branching.instructions(order,plan=dict(route="local",target=target))
        plain["text"] = branching.stable_request(order,style,plain["text"])
        plain["start"] = "def "+target+"(xs):\n"
        plain["text"] += "\nOnly the function body remains to be completed. No other definitions."
        plan,msg = reframe.consult(order,live,target,drafts[:done],plain,style,EXAMPLE)
        used = plan["condition"]!="plain"
        require(call["message"]==msg and dict(plan,slot=index+1,message=version(msg))==v,
                "prompt not reproduced")
        if "attempt" in v:
            require(drafts[v["attempt"]-1]["decision"] in node["parents"],"lost evidence")
        for n in v.get("units",[]):
            ref = live["sources"][n]
            require(ref in node["parents"] and graph.get(ref)["value"]==dict(name=n,text=live["units"][n]),
                    "unbound definition")
        require(any(a["kind"]=="scope" and version(node) in a["parents"]
                    and a["value"]["message"]==version(msg) for a in graph.nodes.values()),
                "missing production use")
        if "prior" in v:
            require(drafts[v["prior"]-1]["decision"] in node["parents"],"missing prior")
        candidate = next((d for d in drafts[done:] if d["calls"]==index+1),None)
        layout = candidate and candidate["trace"]["calls"].get(target)
        notes.append(dict(v,proposal=candidate and candidate["number"],
                          uses=layout and layout["uses"],
                          retained=candidate and candidate["selected"]==candidate["number"]))
    require(len(steps)<=1,"repeated composition")
    trace.update(local=notes,connections=steps)
    return trace


def audit(root):
    values = {}
    for mode,orders in decode(read(root/"results.json"))["arms"].items():
        values[mode] = {}
        for k in orders:
            row = inspect(mode,*receipts(root,mode,k))
            if mode[4:-1] in SHARING:
                def issued(name):
                    return [version({field:c[field] for field in
                            ("operation","device","maximum","message","seed","state","response")})
                            for c in receipts(root,name,k)[2]]
                name = ("basepairwork" if mode[:-1]=="basecohere" else "basecohere")+mode[-1]
                control,trial = issued(name),issued(mode)
                prefix = next((i for i,(a,b) in enumerate(zip(control,trial)) if a!=b),
                              min(len(control),len(trial)))
                row["paired_calls"] = dict(mode=name,control=len(control),trial=len(trial),identical=prefix)
            values[mode][k] = row
    return values


if __name__=="__main__":
    action,*args = sys.argv[1:]
    require(action in ("audit","report"),"action")
    paths = list(map(Path,args))
    sys.stdout.buffer.write(encode(audit(*paths) if action=="audit" else report(*paths,styles=STYLES)))
