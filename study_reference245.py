"""Post-seal only. Follow the installed definition into the actual request and product."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import branching,composition,construct,reframe,workshop
from cpe.studio.comparison import ANALOGY,EXAMPLE
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from study_methods244 import value_only
from study_outcome import receipts
from study_production243 import report
from study_workshop import ordered

STYLES = ("baseunit","basealone","basereclaim","baseexemplar","baseselective")


def examine(order,book,calls,row,style,control):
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
        i = v["active"]
        draft = drafts[i-1]
        require(done and drafts[done-1]["selected"]==i and draft["decision"] in node["parents"],
                "not the active version")
        # Serialized dictionaries may be sorted differently from the installed module.
        live = dict(draft,units=branching.files(draft["text"],draft["trace"]["calls"]))
        if kind=="synthesis":
            proposal = drafts[done]
            edit,body = composition.confirmed(order,live,v["edit"]["target"])
            product = content(workshop.combine(live,edit["target"],body),order)
            require(style=="selective" and edit==v["edit"] and product==proposal["text"]
                    and v["product"]==version(product) and live["sources"][edit["provider"]] in node["parents"]
                    and version(node) in graph.get(proposal["candidate"])["parents"]
                    and proposal["plan"]["route"]=="synthesis","unbound reuse")
            steps.append(dict(v,selected=proposal["selected"]))
            continue
        index = v["slot"]-1
        slot = row["slots"][index]
        target = v["target"]
        call = calls[index]
        require(not used and index>=1 and call["node"]=="retry"
                and slot["requested"]==target and construct.frontier(order,live)[0]==target,
                "invalid local choice")
        plain = branching.instructions(order,plan=dict(route="local",target=target))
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
        first = drafts[slot["proposals"][0]-1] if slot["proposals"] else None
        layout = first and first["trace"]["calls"].get(target)
        source = v.get("provider")
        info = dict(v,base=version(live["text"]),issued=slot["proposals"],
                    uses=layout["uses"] if layout else None,
                    kept=bool(first and first["selected"]==first["number"]),
                    change=first and first["actual"],reference_unchanged=None,
                    final=slot["independent"],matched=False)
        if first and source and first["units"]:
            info["reference_unchanged"] = all(first["sources"].get(k)==live["sources"][k]
                                              for k in v["units"])
        if index<len(control):
            other = control[index]
            if (other["requested"]==target and slot["seed"]==other["seed"]
                    and control[index-1]["product"]==info["base"]):
                info.update(matched=True,plain_same_message=other["message"]==slot["message"],
                            plain_same_response=other["reply"]==slot["reply"],
                            plain_final=other["independent"])
        notes.append(info)
    require(done==len(drafts) and len(steps)==sum(d["plan"]["route"]=="synthesis" for d in drafts),
            "unaccounted trials")
    end = notes[-1]["slot"] if used else len(calls)
    require([v["slot"] for v in notes]==[i for i,s in enumerate(row["slots"],1)
            if i<=end and s["requested"] not in (None,"all")],"unaccounted local commissions")
    return dict(choices=notes,result_use=steps)


def audit(root):
    require(decode(read(root.parent/"e244"/"trials.json"))["variant"]==EXAMPLE,"wrong example")
    data = decode(read(root/"production.json"))
    records = {}
    for key,job in data["orders"].items():
        group = records[key] = {}
        for b in "ab":
            control = job["arms"]["basereclaim"+b]["slots"]
            group["value_only_"+b] = value_only(root,key,b)
            for style in ANALOGY:
                mode = "base"+style+b
                order,book,calls = receipts(root,mode,key)
                group[mode] = examine(order,book,calls,job["arms"][mode],style,control)
    return records


if __name__=="__main__":
    action,folder,*args = sys.argv[1:]
    root = Path(folder)
    require(action in ("audit","report"),"unknown study")
    result = audit(root) if action=="audit" else report(root,*map(Path,args),styles=STYLES)
    sys.stdout.buffer.write(encode(result))
