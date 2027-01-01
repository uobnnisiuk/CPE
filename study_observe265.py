"""G3 measurements for sealed experiments only. No decision or dispatch authority."""
from pathlib import Path
import sys
from cpe.plant import decode,encode,read,require,version
from cpe.studio import binding,branching,instruments,interventions,pool,salvage
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from cross_pair264 import results
from study_duties251 import report
from study_outcome import receipts
from study_workshop import ordered
from study_location263 import fingerprint

STYLES = ("baseunit","basealone","basereclaim","basepairwork","baseretune","baseobserve")


def contrast(order,drafts,plan,tests):
    spec,texts = interventions.coupled(order,drafts)
    left,right = drafts[spec["first"]-1],drafts[-1]
    rows = plan["checks"]
    require(spec=={k:plan[k] for k in spec} and [r["product"] for r in rows]==texts,
            "changed dependency or crossing")
    for row in rows:
        require(row["screen"]==instruments.incident(order,row["product"]),"crossing drift")
        if row["cached"]:
            source = drafts[row["cached"]-1]
            require(row["product"]==source["text"] and source["screen"]==row["screen"],"cache")
    table = dict(base=(left["text"],left["screen"]),AB=(right["text"],right["screen"]))
    table.update({k:(r["product"],r["screen"]) for k,r in zip(("A","B"),rows,strict=True)})
    sets = {}
    for k,(text,check) in table.items():
        t = branching.trace(order,check)
        sets[k] = None
        if t["calls"] and all(c["result"]!="unobserved" for c in t["conditions"]):
            if tests:
                from study_movement153 import outcomes
                sets[k] = outcomes(order,text,tests)
            else:
                sets[k] = set(t["passed"])
    return dict(spec,measurement=results(sets),reserved=plan["reserved"],
                cached=[r["cached"] for r in rows])


def inspect(order,book,calls,tests=None):
    row = dict(refused=[],checks=[],notice=[],crossing=[])
    if not book:
        return row
    graph = Lineage(**book["trial_graph"])
    graph.check()
    drafts = book["attempts"]
    seen,expected = [],{}
    for node in ordered(graph):
        k,v = node["kind"],node["value"]
        if k=="retention":
            d = drafts[len(seen)]
            require(d["selected"]==v["selected"] and version(node)==d["decision"],"retention")
            seen.append(d)
            if not d["screen"]["checked"] and not d["trace"]["calls"]:
                row["refused"].append(dict(step=d["number"],slot=d["calls"],
                        later=len(calls)-d["calls"],reason=d["screen"]["errors"][:1],
                        proposal=bool(binding.expose(order,d))))
            route = d["plan"]["route"]
            if route in ("exposure","crossed","reuse","reclaim"):
                require(expected.pop(route)==d["text"] and d["screen"]==
                        instruments.incident(order,d["text"]),"recheck")
                adopted = d["selected"]==d["number"]
                require(not adopted or (salvage.observed(d) and d["screen"]["verdict"]=="Pass"
                        and d["added"] and not d["lost"]),"authority")
                row["checks"].append(dict(route=route,step=d["number"],slot=d["calls"],
                     observed=salvage.observed(d),passed=d["trace"]["passed"],
                     complete=sorted(pool.complete(d)),adopted=adopted))
        if k in ("exposure","reuse","reclaim"):
            parents = [seen[i-1] for i in v["inputs"]]
            require(all(d["decision"] in node["parents"] for d in parents),"missing links")
            if k=="reuse":
                edit,text = next(salvage.joins(order,*parents))
            elif k=="reclaim":
                edit,text = salvage.alternative(order,parents[0],True)
            else:
                edit,text = binding.expose(order,parents[0])
            expected[k] = content(text,order)
            require(version(expected[k])==v["product"] and edit==v["edit"],"proposal")
        if k=="notice":
            c = calls[v["slot"]-1]
            prefix = binding.notice(v["reason"])
            require(seen[-1]["plan"]["route"]=="exposure" and seen[-1]["trace"]["passed"]
                    and v["prefix"]==prefix and c["maximum"]==1600 and c["node"]=="retry"
                    and c["message"]==dict(calls[0]["message"],
                          text=prefix+calls[0]["message"]["text"]),"commission")
            row["notice"].append(dict(slot=v["slot"],reason=v["reason"],seed=c["seed"]))
        if k=="crossing":
            row["crossing"].append(contrast(order,seen,v,tests))
            hits = [r["product"] for r in v["checks"] if r["screen"]["verdict"]=="Pass"]
            if len(hits)==1:
                expected["crossed"] = hits[0]
    require(len(seen)==len(drafts) and not expected and len(row["crossing"])<=1
            and len(row["notice"])<=1 and len(row["checks"])<=4,"incomplete decisions")
    return row


def audit(root,exam=None):
    data = decode(read(root/"results.json"))
    if exam:
        from studio_evidence import snapshot
        bank = snapshot(exam,data["criteria"])
    rows = {}
    for b in "ab":
        mode,control = "baseobserve"+b,"basepairwork"+b
        rows[mode] = {}
        for key in data["arms"][mode]:
            order,book,calls = receipts(root,mode,key)
            earlier,_,baseline = receipts(root,control,key)
            require(order==earlier,"order drift")
            row = inspect(order,book,calls,decode(bank[key+".exam.json"]) if exam else None)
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
