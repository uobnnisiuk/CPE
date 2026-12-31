"""Post-seal E238. Measure the E234 controls and separate a proposed direction,
an issued synthesis, its public adoption and the final disposition.

Run after studio_evidence check and study_movement153. A second argument
(exam directory) repeats the independent movements and returns counts only.
"""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from bench_playbook import schedule
from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.comparison import OPERATING
from cpe.studio.lineage import Lineage
from study_capacity176 import measure
from study_choices228 import rescore
from study_outcome import receipts
from study_production234 import contrast, profile, summary
from study_production236 import activity, observations
from study_workshop import ordered

STYLES = ("baseunit","basealone","basereclaim","basecomposemap")


def relations(mode, book, row):
    activity(book,row)  # prior reclaim and reuse actions
    if not book:
        return
    hypotheses, actions = row["opportunities"],row["interventions"]
    drafts = book["attempts"]
    graph = Lineage(**book["trial_graph"])
    completed,issued = 0,0
    for node in ordered(graph):
        kind,plan,parents = node["kind"],node["value"],node["parents"]
        if kind=="retention":
            completed += 1
        if kind not in ("relation","synthesis"):
            continue
        active,inputs = plan["active"],plan["inputs"]
        require(mode.startswith("basecomposemap") and completed and active==drafts[completed-1]["selected"]
                and all(1<=i<=completed and drafts[i-1]["decision"] in parents for i in [active,*inputs]),
                "unbound relation prefix")
        item = dict(plan,ref=version(node),after_trial=completed,
                    base_observation=observations(drafts[active-1]),
                    input_observations=[observations(drafts[n-1]) for n in inputs])
        if kind=="relation":
            hypotheses.append(dict(item,issued_step=None))
            continue
        issued += 1
        require(issued==1 and hypotheses and hypotheses[-1]["ref"]==parents[0]
                and hypotheses[-1]["decision"]=="propose" and hypotheses[-1]["inputs"]==inputs
                and hypotheses[-1]["active"]==active and completed<len(drafts),"unbound synthesis")
        d = drafts[completed]
        c = graph.get(d["candidate"])
        require(d["plan"]["route"]==kind and d["base"]==active and d["number"]==completed+1
                and c["kind"]=="candidate" and item["ref"] in c["parents"]
                and c["value"]==dict(text=plan["product"],number=d["number"],plan=d["plan"])
                and plan["product"]==version(d["text"]) and d["calls"]==drafts[completed-1]["calls"],
                "wrong synthesized trial")
        result = observations(d)
        full = result["observed"] and len(result["passed"])==len(d["trace"]["conditions"])
        require(full==(d["screen"]["verdict"]=="Pass") and full==(d["selected"]==d["number"]),
                "synthesis adoption drift")
        hypotheses[-1]["issued_step"] = d["number"]
        actions.append(dict(item,route=kind,step=d["number"],slot=d["calls"],
                            relation=hypotheses[-1]["ref"],result=result,actual=d.get("actual"),
                            selected=d["selected"],adopted=full,retained=row["selected"]==d["number"]))
    actions.sort(key=lambda p:p["step"])
    row["extra"] = [p["step"] for p in actions]
    require(issued==sum(t["route"]=="synthesis" for t in row["trials"]),"missing synthesis")


def report(root, exam=None):
    campaign = decode(read(root/"campaign.json"))
    results = decode(read(root/"results.json"))
    movement = decode(read(root/"movement.json"))
    modes = campaign["modes"]
    require({s+b for s in STYLES for b in "ab"}==set(modes)==movement.keys()
            ==results["arms"].keys()==results["archives"].keys(),"arm coverage")
    orders = {f"q{i+1}":dict(arms={}) for i in range(len(results["arms"][modes[0]]))}
    require(orders and {k+".exam.json" for k in orders}==results["criteria"].keys(),"order coverage")
    sequence = schedule(modes,orders)
    if exam:
        from studio_evidence import snapshot
        bank = snapshot(exam,results["criteria"])
    common = {}
    for mode in modes:
        size,_,seed = OPERATING[mode]
        path = root/(mode+".zip")
        require(size=="base" and digest(read(path))==results["archives"][mode]
                and results["arms"][mode].keys()==orders.keys()==movement[mode].keys(),"archive coverage")
        with ZipFile(path) as archive:
            for key,job in orders.items():
                grade = results["arms"][mode][key]
                row,_,pin,kind,obj = measure(root,archive,campaign["cohort"],mode,key,grade)
                order,book,calls = receipts(root,mode,key)
                scores = movement[mode][key]
                require(kind=="library" and order.get("linkage")=="dag/1" and obj["seed"]==seed
                        and row["sequence"]==sequence[mode,key] and job.setdefault("input",pin)==pin
                        and job.setdefault("independent_cases",scores["cases"])==scores["cases"]
                        and common.setdefault("limits",obj["limits"])==obj["limits"]
                        and common.setdefault("model",obj["installation"])==obj["installation"],
                        "unmatched run")
                if exam:
                    cases = decode(bank[key+".exam.json"])
                    job["arms"][mode] = rescore(order,book["attempts"] if book else [],cases,scores)
                else:
                    job["public_cases"] = [dict(name=a["name"],count=len(a["tests"])) for a in order["api"]]
                    row.update(seed=seed,exam_ns=grade["exam_ns"])
                    row["resources"].update({k:grade["usage"][k] for k in ("inference_ns","test_ns")})
                    job["arms"][mode] = profile(order,book,calls,row,scores,obj["limits"])
                    relations(mode,book,row)
    if exam:
        return dict(orders=orders)
    for job in orders.values():
        arms = job["arms"]
        job["pairs"] = {style+b:{s+b:contrast(arms[s+b],arms[style+b]) for s in STYLES[:i]}
                        for i,style in enumerate(STYLES) if i>=2 for b in "ab"}
    totals = {s:summary(orders,s) for s in STYLES}
    for style,counts in totals.items():
        rows = [job["arms"][style+b] for job in orders.values() for b in "ab"]
        counts.update(opportunities=Counter(o["decision"] for r in rows for o in r["opportunities"]),
                      issued=Counter(p["route"] for r in rows for p in r["interventions"]),
                      installed=Counter(p["route"] for r in rows for p in r["interventions"] if p["adopted"]))
    return dict(**common,orders=orders,totals=totals)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(*map(Path,sys.argv[1:]))))
