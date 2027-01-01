"""Sealed histories only. Validate commissions and costs without consulting acceptance."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, components, instruments, interventions, workshop
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from study_duties251 import report
from study_outcome import receipts
from study_workshop import ordered

STYLES = ("baseunit","basealone","basereclaim","basepairwork","baseretune","baselocate")


def fingerprint(c):
    return version({k:c[k] for k in ("operation","device","maximum","message","seed","state","response")})


def inspect(order,book,calls):
    row = dict(opportunities=[],checks=[],remake=None,installed=[])
    if not book:
        return row
    graph = Lineage(**book["trial_graph"])
    graph.check()
    drafts = book["attempts"]
    for i in range(1,len(calls)):
        seen = [d for d in drafts if d["calls"]<=i]
        if seen:
            active = drafts[seen[-1]["selected"]-1]
            name = interventions.focus(order,active)
            why = interventions.discrepancy(order,active,name) if name else None
            row["opportunities"].append(dict(slot=i+1,active=active["number"],
                target=name,shape=why,remake=interventions.unresolved(order,active,seen),
                actionable=bool(name and next(interventions.reductions(order,active,name),None))))
    def assemble(d,name,body):
        live = dict(d,units=branching.files(d["text"],d["trace"]["calls"]))
        return content(workshop.combine(live,name,content(body,order)),order)
    products = {}
    seen = []
    for node in ordered(graph):
        k,v = node["kind"],node["value"]
        if k=="retention":
            seen.append(drafts[len(seen)])
            require(seen[-1]["selected"]==v["selected"],"retained version changed")
        if k not in ("counterfactual","restart-duty"):
            continue
        d = drafts[v["active"]-1]
        name = v["target"]
        require(seen and seen[-1]["selected"]==v["active"] and d["decision"] in node["parents"]
                and interventions.focus(order,d)==name,"source drift")
        if k=="counterfactual":
            require(len(row["checks"])<3 and "ablation" not in products
                    and d["sources"][name] in node["parents"] and v["origin"]==version(d["text"])
                    and v["reserved"]>0,"bounds")
            options = list(interventions.reductions(order,d,name))
            edit,body = options[len(row["checks"])]
            text = assemble(d,name,body)
            require(v["edit"]==edit and v["product"]==text and
                    instruments.incident(order,text)==v["screen"],"changed mutation or public observation")
            row["checks"].append(dict(active=v["active"],edit=edit,product=version(text),
                target=name,verdict=v["screen"]["verdict"],
                passed=branching.trace(order,v["screen"])["passed"],left=v["reserved"]))
            if v["screen"]["verdict"]=="Pass":
                products["ablation"] = text
        else:
            i = v["slot"]
            c = calls[i-1]
            reason = interventions.unresolved(order,d,seen)
            msg = components.commission(order,name,"front")
            require(reason and not row["remake"] and c["node"]=="retry" and c["maximum"]==900
                    and version(msg)==v["message"] and c["message"]==msg
                    and v==dict(reason,slot=i,message=version(msg))
                    and seen[-1]["calls"]<i and drafts[v["tried"]-1]["decision"] in node["parents"]
                    and drafts[v["base"]-1]["decision"] in node["parents"],"remake drift")
            row["remake"] = dict(v,seed=c["seed"])
            products["isolated"] = assemble(d,name,msg["start"]+c["response"]["text"])
    require(len(seen)==len(drafts),"missing decisions")
    for d in drafts:
        route = d["plan"]["route"]
        if route not in ("ablation","isolated"):
            continue
        source = drafts[d["base"]-1]
        name = d["plan"]["target"]
        require(d["text"]==products.pop(route) and d["screen"]==instruments.incident(order,d["text"]),
                "unbound product")
        installed = d["selected"]==d["number"]
        if installed:
            require(d["actual"]["changed"]==[name] and d["added"] and not d["lost"]
                    and all(c["result"]!="unobserved" for c in d["trace"]["conditions"])
                    and (route=="isolated" or d["screen"]["verdict"]=="Pass")
                    and all(d["sources"][a]==ref for a,ref in source["sources"].items() if a!=name),
                    "unexpected impact")
        row["installed"].append(dict(route=route,step=d["number"],selected=installed,
            public=d["screen"]["verdict"],gained=d["added"],lost=d["lost"]))
    require(not products,"missing version")
    return row


def audit(root):
    rows = {}
    for b in "ab":
        mode,control = "baselocate"+b,"basepairwork"+b
        rows[mode] = {}
        for key in decode(read(root/"results.json"))["arms"][mode]:
            order,book,calls = receipts(root,mode,key)
            earlier,_,baseline = receipts(root,control,key)
            require(order==earlier,"order drift")
            row = inspect(order,book,calls)
            n = next((j for j,(x,y) in enumerate(zip(baseline,calls)) if fingerprint(x)!=fingerprint(y)),
                     min(len(baseline),len(calls)))
            row["matched"] = dict(control=control,identical=n,before=len(baseline),after=len(calls),
                                  displaced=[c["node"] for c in baseline[n:]],
                                  actual=[c["node"] for c in calls[n:]])
            rows[mode][key] = row
    return rows


if __name__=="__main__":
    action,*args = sys.argv[1:]
    require(action in ("report","audit"),"action")
    paths = list(map(Path,args))
    sys.stdout.buffer.write(encode(audit(*paths) if action=="audit" else report(*paths,styles=STYLES)))
