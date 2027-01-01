"""Post-seal E236. Apply E234 meters to both orders and bind additional work to G3.

Run after studio_evidence check and study_movement153. With the exam directory
as second argument, remeasure independent movements as aggregate counts only.
An opportunity is not a proposal. Adoption and terminal retention are distinct.
"""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from bench_playbook import schedule
from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import pool, salvage
from cpe.studio.comparison import OPERATING
from cpe.studio.lineage import Lineage
from study_capacity176 import measure
from study_choices228 import rescore
from study_outcome import receipts
from study_production234 import ORDERS, contrast, profile, summary
from study_workshop import ordered

STYLES = ("baseunit","basealone","basereclaim","basecontextual")
ROUTES = ("reclaim","reuse","transplant","handover","synthesis")


def observations(draft):
    return dict(step=draft["number"],product=version(draft["text"]),
                observed=salvage.observed(draft),complete=sorted(pool.complete(draft)),
                passed=draft["trace"]["passed"])


def activity(book, row):
    opportunities, proposals = [], []
    row.update(opportunities=opportunities,interventions=proposals)
    if not book:
        return
    drafts = book["attempts"]
    graph = Lineage(**book["trial_graph"])
    completed = 0
    for node in ordered(graph):
        kind,plan = node["kind"],node["value"]
        if kind=="retention":
            completed += 1
        if kind not in (*ROUTES,"opportunity"):
            continue
        if kind=="opportunity" and "retry" in plan:
            # E252 routes an inference, not a transplant. Audited by study_regroup253.
            continue
        active,inputs = plan["active"],plan["inputs"]
        require(completed and active==drafts[completed-1]["selected"]
                and all(1<=n<=completed for n in inputs),"wrong planning prefix")
        live = drafts[active-1]
        refs = node["parents"]
        require(all(drafts[n-1]["decision"] in refs for n in [active,*inputs]),
                "missing retention dependency")
        item = dict(plan,ref=version(node),after_trial=completed,
                    base_observation=observations(live),
                    input_observations=[observations(drafts[n-1]) for n in inputs])
        if kind=="opportunity":
            missing = {c["id"] for c in live["trace"]["conditions"] if c["result"]!="passed"}
            require(set(plan["failed"])<=missing, "not an unmet public condition")
            opportunities.append(item)
            continue
        draft = drafts[completed]
        candidate = graph.get(draft["candidate"])
        require(draft["plan"]["route"]==kind and draft["base"]==active
                and candidate["kind"]=="candidate" and item["ref"] in candidate["parents"]
                and candidate["value"]["text"]==plan["product"]==version(draft["text"])
                and candidate["value"]["number"]==draft["number"]==completed+1,
                "unbound intervention")
        if kind=="transplant":
            edit = plan["edit"]
            receiver,donor = inputs
            opportunity, = [o for o in opportunities if o["ref"] in refs]
            source = live["sources"][edit["unit"]]
            require(opportunity["active"]==receiver==active and donor in opportunity["inputs"]
                    and opportunity["decision"]=="propose" and source in refs
                    and graph.get(source)["value"]==dict(name=edit["unit"],text=live["units"][edit["unit"]])
                    and 1<=edit["source_line"]<=len(drafts[donor-1]["text"].splitlines())
                    and 1<=edit["target_line"]<=len(live["text"].splitlines()),"unbound transplant")
            item.update(opportunity=opportunity["ref"],donor=donor,receiver=receiver,
                        unit=edit["unit"])
        item.update(route=kind,step=draft["number"],slot=draft["calls"],
                    result=observations(draft),actual=draft.get("actual"),
                    selected=draft["selected"],adopted=draft["selected"]==draft["number"],
                    retained=row["selected"]==draft["number"])
        proposals.append(item)
    row["extra"] = [p["step"] for p in proposals]
    require(row["extra"]==[t["step"] for t in row["trials"] if t["route"] in ROUTES],
            "incomplete intervention ledger")


def report(root, exam=None):
    campaign = decode(read(root/"campaign.json"))
    results = decode(read(root/"results.json"))
    movement = decode(read(root/"movement.json"))
    modes = campaign["modes"]
    sequence = schedule(modes,ORDERS)
    require({s+b for s in STYLES for b in "ab"}==set(modes)==movement.keys()
            ==results["arms"].keys()==results["archives"].keys(),"arm coverage")
    if exam:
        from studio_evidence import snapshot
        bank = snapshot(exam,results["criteria"])
    orders = {key:dict(arms={}) for key in ORDERS}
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
                    activity(book,row)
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
