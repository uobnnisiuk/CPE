"""After sealed replay only. Trace whether the actual combination first met the
independent criteria. This cannot predict later work without that operation.
"""
from pathlib import Path
import sys

from cpe.plant import digest, encode, require, version
from cpe.studio import branching, pool
from cpe.studio.work import content
from study_fold200 import binding, baseline
from study_outcome import receipts
from study_workshop import Lineage, ordered


def evidence(order,draft,trials):
    step = draft["number"]
    trial = trials[step-1]
    trace = branching.trace(order,draft["screen"])
    require(trace==draft["trace"] and trial["step"]==step
            and trial["public"]==draft["screen"]["verdict"],"combination screen drift")
    incomplete = {r["name"] for r in trace["conditions"] if r["result"]!="passed"}
    names = {a["name"] for a in order["api"]}
    return dict(step=step,product=digest(draft["text"].encode()),selected=draft["selected"],
                public=trial["public"],cases=trace["passed"],complete=sorted(names-incomplete),
                passed=trial["passed"])


def combinations(order,material,row,control):
    graph = Lineage(**material["trial_graph"])
    graph.check()
    marks = [n for n in ordered(graph) if n["kind"]=="combination"]
    drafts = material["attempts"]
    trials = row["trials"]
    joins = [d for d in drafts if d["plan"]["route"]=="combination"]
    require(len(marks)==len(joins) and len(trials)==len(drafts),"combination coverage")
    results = []
    for node,joined in zip(marks,joins,strict=True):
        step = joined["number"]
        pair = node["value"]
        require(1<=pair["base"]<pair["donor"]==step-1,"combination timing")
        base,donor = (drafts[pair[k]-1] for k in ("base","donor"))
        require(donor["plan"]["route"]=="scan" and base["number"]==donor["base"]
                and joined["base"]==donor["selected"]
                and donor["calls"]==joined["calls"] and donor["tools"]+1==joined["tools"]
                and version(node) in graph.get(joined["candidate"])["parents"]
                and {base["decision"],donor["decision"]}<=set(node["parents"]),
                "combination lineage")
        source = pool.combine(order,base,donor)
        require(source and content(source,order)==joined["text"],"combination product drift")
        a,b,c = (evidence(order,d,trials) for d in (base,donor,joined))
        covered = set(a["complete"])|set(b["complete"])
        require(covered=={entry["name"] for entry in order["api"]},"missing public API")
        before = set(a["cases"])|set(b["cases"])
        selected = row["selected"]==step
        shipped = selected and row["delivered"]
        results.append(dict(base=a,donor=b,combined=c,call=joined["calls"],
            donor_only=sorted(covered-set(a["complete"])),base_only=sorted(covered-set(b["complete"])),
            lost_after_join=sorted(before-set(c["cases"])),
            newly_passed=c["passed"] and not (a["passed"] or b["passed"]),
            first_pass=c["passed"] and not any(t["passed"] for t in trials[:step-1]),
            retained=selected,delivered=shipped,unit_delivered=control["delivered"]))
    return results


def report(root):
    def bind(*args):
        return binding(*args,adapter=pool)
    data = baseline.report(root,styles=("unit","pool"),
                           modes=["baseunita","basepoola","basepoolb","baseunitb"],
                           keys=["q1","q2"],pairs=(("unit","pool"),),bind=bind)
    for key,order in data["orders"].items():
        for suffix in ("a","b"):
            mode = "basepool"+suffix
            row = order["arms"][mode]
            if row["binding"]["captured"]:
                original,book,_ = receipts(root,mode,key)
                control = order["arms"]["baseunit"+suffix]
                row["binding"]["combinations"] = combinations(original,book,row,control)
    return data


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]))))
