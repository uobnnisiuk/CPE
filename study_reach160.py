"""Measure the route from an input choice to a physical change. Post-seal only."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio.instruments import compact
from cpe.studio.lineage import Lineage
from study_outcome import receipts
from study_workshop import ordered


def exposure(order,data,calls):
    graph = Lineage(**data["trial_graph"])
    graph.check()
    drafts = data["attempts"]
    edits = iter(c for c in calls if c["state"]=="ok" and c["node"]=="retry")
    selected = None
    active = None
    records = []
    pending = None
    for node in ordered(graph):
        kind,v = node["kind"],node["value"]
        if kind=="retention":
            selected = drafts[v["selected"]-1]
        if kind=="intervention-result":
            design = graph.get(v["design"])
            base = design["value"]
            report = v["report"]
            require(design["kind"]=="intervention" and base["base"]==selected["candidate"]
                    and report["draft"]==selected["number"] and report["hypothesis"]==base["plan"]
                    and report["required"]==base["case"],"experiment on stale version")
            original = base["case"]["args"][0]
            target = base["outputs"][0]
            api = next(a for a in order["api"] if a["name"]==target)
            cases = [i for i,t in enumerate(api["tests"],1) if version(t)==version(base["case"])]
            tested = [t["result"] for t in selected["trace"]["conditions"]
                      if t["name"]==target and t["case"] in cases and t["result"]!="passed"]
            require(tested,"no public issue")
            plan = base["plan"]
            runs = report["runs"]
            if runs:
                require(plan and plan["action"]=="test","unplanned run")
                changed = decode(plan["change"].encode())
                expected = [(xs,k) for xs in (original,changed) for k in base["outputs"]]
                require(version(original)!=version(changed)
                        and expected==[(r["xs"],r["output"]) for r in runs],"different pair")
            for ref,r in zip(v["measurements"],runs,strict=True):
                m = graph.get(ref)
                item = m["value"]
                value = item["result"]
                require(ref in node["parents"] and m["kind"]=="measurement" and
                        item["files"]=={"product.py":version(selected["text"])} and
                        item["entry"]==r["output"] and version(item["xs"])==version(r["xs"])
                        and value["ok"]==r["ok"] and r["observed"]==value.get("value")
                        and r["error"]==value.get("error") and
                        r["changes"]==(value.get("trace",[])[:5] if r["output"]==target else []),
                        "unbound result")
            n = len(base["outputs"])
            differences = {k: (version(a["observed"])!=version(b["observed"])
                               if a["ok"] and b["ok"] else None)
                           for k,a,b in zip(base["outputs"] if runs else [],runs[:n],runs[n:],strict=True)}
            active = dict(draft=selected["number"],target=target,public=tested,
                          action=plan["action"] if plan else "invalid plan",
                          attempted=len(runs),observed=sum(r["ok"] for r in runs),
                          changed=differences,delivered_packet=False)
            records.append(active)
            pending = (version(node),report)
        if kind=="scope":
            c = next(edits)
            require(version(c["message"])==v["message"] and version(c["response"]["text"])==v["response"]
                    and selected["candidate"]==v["base"],"unbound edit")
            if pending:
                ref,report = pending
                require(ref in node["parents"],"missing intervention")
                text = c["message"]["text"]
                active.update(delivered_packet=compact(report).replace("<|","< |") in text,
                              rows_in_message=sum(compact(r).replace("<|","< |") in text
                                                  for r in report["runs"]),
                              seed=c["seed"],unit=v["unit"])
                pending = None
        if kind=="discard":
            active = None
        if kind=="effect" and active:
            require(not pending and v["active"]==selected["candidate"],"missing result")
            proposal = next(d for d in drafts if d["candidate"]==v["proposal"])
            active.update(proposed=proposal["number"],adopted=selected["number"],
                          public_gain=v["gain"],proposal_lost=proposal["lost"])
            active = None
    require(next(edits,None) is None,"missing edit")
    return records


def study(era):
    root = Path("records")/era
    result = {}
    for mode,keys in decode(read(root/"results.json"))["arms"].items():
        result[mode] = {}
        for key in keys:
            order,data,calls = receipts(root,mode,key)
            if not data:
                result[mode][key]=None
                continue
            if mode=="renewlong":
                require(len({version(c["message"]) for c in calls})==1,"dependent retry")
            result[mode][key] = dict(experiments=exposure(order,data,calls),
                public_gains=[d["added"] for d in data["attempts"]],
                routes=[d["plan"]["target"] for d in data["attempts"]],
                selection=[d["selected"] for d in data["attempts"]])
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(sys.argv[1])))
