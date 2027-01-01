"""Post-closure. Follow the same supplier into a consumer or a deferred attempt."""
import ast
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import components,instruments
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from study_duties251 import report
from study_outcome import receipts
from study_regroup253 import track
from study_workshop import ordered

STYLES = ("baseunit","basealone","basereclaim","basepairwork","baseadaptwork","baseretune","baselinkwork")
CONTROLS = {"baseadaptwork":"basepairwork","baselinkwork":"baseretune"}


def inspect(mode,order,book,calls):
    row = track(mode,order,book,calls)
    if not book:
        return row
    graph = Lineage(**book["trial_graph"])
    graph.check()
    roles,latest,decisions,links = {},{},{},[]
    api = {a["name"]:a for a in order["api"]}
    review = None
    for node in ordered(graph):
        kind,v = node["kind"],node["value"]
        if kind=="duty-result":
            name = v["target"]
            latest[name] = version(node)
            if v["retained"]:
                text = graph.get(v["source"])["value"]["source"]
                roles[name] = (version(node),v,content(text,dict(order,api=[api[name]])))
        if kind=="duty-review":
            p,t = v["provider"],v["target"]
            supply,r,body = roles[p]
            slot = v["slot"]
            prior = roles[t][1]["passed"] if t in roles else None
            require(mode[:-1] in CONTROLS and not decisions and t in latest
                    and {latest[t],supply}<=set(node["parents"])
                    and r["slot"]<slot and r["passed"]==list(range(1,len(api[p]["tests"])+1))
                    and prior==v["prior"] and components.scope(order,p,t)==v["relation"],
                    "review without a basis")
            review = version(node)
            decisions[review] = dict(v,source=r["slot"],body=version(body))
        if kind=="duty-consumer":
            c = calls[slot-1]
            msg = components.use_result(order,p,t)
            require(review in node["parents"] and c["message"]==msg
                    and c["node"]=="retry" and c["maximum"]==900
                    and version(msg)==v["message"] and v["body"]==msg["start"]+c["response"]["text"],
                    "different commission")
            decisions[review]["commission"] = version(msg)
        if kind=="duty-link":
            src = v["product"]
            require(supply in node["parents"] and src.startswith(body+"\n") and
                    v["screen"]==instruments.incident(order,src),"link drift")
            if v["automatic"]:
                options,method = components.consumer(order,p,t)
                require(len(options)==1,"ambiguous method")
            else:
                prop, = [graph.get(h)["value"] for h in node["parents"] if graph.get(h)["kind"]=="duty-consumer"]
                method = prop["body"]
            require(content(body+"\n"+content(method,order),order)==src,"swapped consumer")
            checked = v["screen"]["checked"]
            uses,loads = None,None
            if checked:
                uses = v["screen"]["layout"][t]["uses"]
                f, = [f for f in ast.parse(src).body if isinstance(f,ast.FunctionDef) and f.name==t]
                loads = sum(isinstance(n,ast.Name) and n.id=="shared_value"
                            and isinstance(n.ctx,ast.Load) for n in ast.walk(f))
            links.append(dict(automatic=v["automatic"],checked=checked,install=v["install"],
                              uses=uses,loads=loads,product=version(src)))
            if v["install"]:
                d, = [d for d in book["attempts"] if d["plan"]["route"]=="dependent"]
                require(d["text"]==src and d["screen"]==v["screen"] and
                        version(node) in graph.get(d["candidate"])["parents"],"different trial")
                links[-1].update(step=d["number"],selected=d["selected"])
    require(len(links)<=2 and sum(r["install"] for r in links)==sum(
        d["plan"]["route"]=="dependent" for d in book["attempts"]),"link count")
    row.update(reviews=list(decisions.values()),links=links)
    return row


def audit(root):
    campaigns = {}
    for mode,orders in decode(read(root/"results.json"))["arms"].items():
        campaigns[mode] = {}
        for key in orders:
            row = inspect(mode,*receipts(root,mode,key))
            if mode[:-1] in CONTROLS:
                parent = CONTROLS[mode[:-1]]+mode[-1]
                def issued(m):
                    return [version({k:c[k] for k in
                            ("operation","device","maximum","message","seed","state","response")})
                            for c in receipts(root,m,key)[2]]
                original,actual = issued(parent),issued(mode)
                n = next((i for i,(a,b) in enumerate(zip(original,actual)) if a!=b),
                         min(len(original),len(actual)))
                row["matched"] = dict(control=parent,identical=n,before=len(original),after=len(actual))
            campaigns[mode][key] = row
    return campaigns


if __name__=="__main__":
    action,*args = sys.argv[1:]
    require(action in ("audit","report"),"action")
    paths = list(map(Path,args))
    sys.stdout.buffer.write(encode(audit(*paths) if action=="audit" else report(*paths,styles=STYLES)))
