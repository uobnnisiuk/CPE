"""After sealing, measure the opportunity, actual link and consumer sensitivity."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import construct
from cpe.studio.instruments import compact
from cpe.studio.lineage import Lineage
from study_outcome import receipts
from study_reuse155 import sensitivity
from study_workshop import ordered


def steps(mode,order,data,calls):
    if not data:
        return []
    graph = Lineage(**data["trial_graph"])
    graph.check()
    drafts = {d["candidate"]:d for d in data["attempts"]}
    nodes = list(ordered(graph))
    events = []
    retries = iter(c for c in calls if c["node"]=="retry" and c["state"]=="ok")
    for i,node in enumerate(nodes):
        if node["kind"]!="scope":
            continue
        v = node["value"]
        call = next(retries)
        require(version(call["message"])==v["message"] and
                version(call["response"]["text"])==v["response"],"retry drift")
        base = drafts[v["base"]]
        task = construct.frontier(order,base)
        opportunities = construct.transfers(order,task) if task and not v["stalled"] else []
        offered = nodes[i-1]["kind"]=="available"
        require(offered==(mode=="usecurrent" and bool(opportunities)),"transfer trigger")
        proposal = drafts.get(version(nodes[i+1]))
        item = dict(base=base["number"],target=v["unit"],seed=call["seed"],offered=offered,
                    draft=proposal and proposal["number"],providers={})
        events.append(item)
        if not opportunities:
            continue
        refs = {s["function"]:base["sources"][s["function"]] for s in opportunities}
        require(task[0]==v["unit"],"changed target")
        if offered:
            evidence = nodes[i-1]
            require(evidence["value"]==dict(base=v["base"],target=v["unit"],samples=opportunities,
                                            providers=refs) and
                    set(refs.values())<=set(evidence["parents"]) and
                    compact(opportunities).replace("<|","< |") in call["message"]["text"],
                    "stale samples")
        for name,source in refs.items():
            pair = dict(provider=name,consumer=v["unit"])
            item["providers"][name] = dict(source=source,base=sensitivity(order,base,pair),
                same_source=proposal and proposal["sources"].get(name)==source,
                proposed=proposal and sensitivity(order,proposal,pair))
    require(next(retries,None) is None,"extra retry")
    return events


def study(root):
    results = {}
    for key in decode(read(root/"results.json"))["arms"]["isolateunit"]:
        cases = [receipts(root,m,key) for m in ("isolateunit","usecurrent")]
        require(cases[0][0]==cases[1][0],"different inputs")
        common = 0
        for a,b in zip(cases[0][2],cases[1][2]):
            if any(a[k]!=b[k] for k in ("seed","node","message","state")):
                break
            if a.get("response",{}).get("text")!=b.get("response",{}).get("text"):
                break
            common+=1
        results[key] = dict(common=common,arms={m:steps(m,*args)
            for m,args in zip(("isolateunit","usecurrent"),cases,strict=True)})
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path("records/e158"))))
