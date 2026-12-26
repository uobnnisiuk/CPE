"""After sealing ONLY. Trace intent, actual edits, subsequent readings and eventual acceptance."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import purpose
from cpe.studio.lineage import Lineage
from paired_purpose import ROUTES, intervention
from study_workshop import ordered, report as workshop


def journey(archive, key, grades, matched, panel):
    prefix = key+"/runs/job/"
    material = decode(archive.read(prefix+"g3.json"))["material"]
    if not material:
        require(not matched or key not in matched["pairs"],"unbound comparison")
        return dict(assessments=[],edits=[],measurements=[],diagnosis=None,terminal=None)
    raw = archive.read(key+"/input.json")
    order = decode(raw)
    calls = [e["details"] for e in map(decode,archive.read(prefix+"events.jsonl").splitlines())
             if e["event"]=="Inference"]
    graph = Lineage(**material["trial_graph"])
    graph.check()
    attempts = material["attempts"]
    estimates, changes, observations = [],[],[]
    links = {}
    def accepted(n):
        grade = grades["trial"+str(n)]
        require(grade["product"]==digest(attempts[n-1]["text"].encode()),"draft drift")
        return grade["passed"]
    for node in ordered(graph):
        kind, r = node["kind"],node["value"]
        if kind=="test-result":
            observations.append(dict(method=r["operation"],available=r["available"],ref=version(node)))
        if kind=="distance":
            num = r["number"]
            d = attempts[num-1]
            require(d["text"]==r["text"] and r["g1"]==version(order)
                    and d["candidate"] in node["parents"],"unbound estimate")
            state = r["estimate"] or {}
            quote = state.get("evidence","").strip()
            anchors = [name for name,src in {"request":order["request"],**order["files"]}.items()
                       if quote and quote in src]
            require(anchors==r["quote_in"],"different source")
            estimate = dict(ref=version(node),draft=num,passed_after_seal=accepted(num),
                            state=state.get("state","invalid"),action=state.get("action"),
                            anchors=anchors,remaining=r["remaining"],previous=r["previous"],
                            assessment=state,reader=r["recipient"])
            if r["previous"] and "change" in r["previous"]:
                links[r["previous"]["change"]]["reobserved"]=estimate["ref"]
            estimates.append(estimate)
        if kind=="change":
            record = graph.get(r["assessment"])["value"]
            n = record["number"]
            require(r["base"]==attempts[n-1]["candidate"],"base drift")
            product, = (d for d in attempts if version(node) in graph.get(d["candidate"])["parents"])
            call = calls[product["calls"]-1]
            route = r["method"]
            response = call["response"]["text"]
            require(call["node"]=="revise-"+route and version(response)==r["response"]
                    and version(call["message"])==r["message"]
                    and purpose.writer(order,record,route)==call["message"] and
                    product["text"]==purpose.apply(order,record,route,response)
                    and version(product["text"])==r["product"] and
                    r["diff"]==purpose.difference(record["text"],product["text"]),"edit drift")
            edit = dict(ref=version(node),estimate=r["assessment"],method=route,
                        requested=record["estimate"]["action"],base=n,draft=product["number"],
                        selected=product["selected"],same=record["text"]==product["text"],
                        was=accepted(n),became=accepted(product["number"]),
                        kept=accepted(product["selected"]),reobserved=None)
            links[edit["ref"]]=edit
            changes.append(edit)
    plan = intervention(raw,graph,material,calls) if matched else None
    require((plan is not None)==(key in (matched or {"pairs":{}})["pairs"]),"missing intervention")
    diagnosis = None
    if plan:
        pair = plan[0]
        require(pair==matched["pairs"][key],"different intervention")
        samples = {k:matched["samples"][key+"-"+k] for k in ROUTES}
        votes = panel["estimates"][key]
        outcomes = {k:v["passed"] for k,v in votes.items()}
        actual = pair["actual"]
        identical = (samples[actual]["product"]==attempts[changes[0]["draft"]-1]["text"]
                     if actual else None)
        diagnosis = dict(**pair,keep=accepted(1),passed=outcomes,replicated=identical,
                         tokens=sum(x["input"]+x["output"] for x in samples.values()),
                         wall_ns=sum(x["wall_ns"] for x in samples.values()))
    return dict(assessments=estimates,edits=changes,measurements=observations,
                diagnosis=diagnosis,terminal=material["stop"])


def report(*eras):
    orders, totals, mechanisms, comparisons = {},Counter(),Counter(),Counter()
    costs = {m:Counter() for m in ("carry","purpose")}
    seen = set()
    for era in eras:
        root = Path("records")/era
        summary = workshop(era)
        require(encode(summary)==read(root/"workshop.json"),"changed production totals")
        results,matched,panel = (decode(read(root/name)) for name in
                                 ("results.json","matched.json","matched-votes.json"))
        with ZipFile(root/"purpose.zip") as archive:
            for key,entry in summary["orders"].items():
                sig = entry["signatures"][0]["order"]
                require(sig not in seen,"reused order")
                seen.add(sig)
                row = journey(archive,key,results["arms"]["purpose"][key]["grades"],matched,panel)
                row.update(comparison=entry["outcome"],same_first=entry["same_first"],arms=entry["arms"])
                orders[era+"/"+key]=row
                for mode,item in entry["arms"].items():
                    costs[mode].update({k:item[k] for k in
                        ("calls","tools","total_tokens","elapsed_ns","interventions","versions")})
                    costs[mode].update(delivered=int(item["shipped"]),ever=int(bool(item["qualified"])))
                control,method = (entry["arms"][k] for k in ("carry","purpose"))
                both = bool(entry["same_first"])
                totals.update(orders=1,matched=int(both),first=int(both and method["initial"] is True),
                    added=int(both and method["initial"] is False and not control["shipped"] and method["shipped"]),
                    lost_control=int(control["shipped"] and not method["shipped"]),
                    lost_initial=int(method["initial"] is True and not method["shipped"]),
                    lost_qualified=int(bool(method["qualified"]) and not method["shipped"]))
                for est in row["assessments"]:
                    mechanisms[est["state"]+("_passed" if est["passed_after_seal"] else "_failed")]+=1
                    mechanisms["located_quotes"]+=bool(est["anchors"])
                    mechanisms["assessments"]+=1
                for edit in row["edits"]:
                    mechanisms.update(edits=1,remeasured=int(bool(edit["reobserved"])),
                                      gained=int(not edit["was"] and edit["became"]),
                                      lost=int(edit["was"] and not edit["became"]))
                test = row["diagnosis"]
                if test:
                    comparisons.update(orders=1,calls=len(ROUTES),keep=int(test["keep"]),
                                       tokens=test["tokens"],wall_ns=test["wall_ns"])
                    comparisons.update({k:int(v) for k,v in test["passed"].items()})
    return dict(orders=orders,totals=totals,production=costs,estimates=mechanisms,diagnostics=comparisons)


if __name__=="__main__":
    require(sys.argv[1:] in (["e129"],["e130"],["e129","e130"]),"cohort")
    sys.stdout.buffer.write(encode(report(*sys.argv[1:])))
