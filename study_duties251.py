"""Post-seal production metrics after studio_evidence check and study_movement153.

The first trial is the first complete product submitted for a check, possibly
an assembly after multiple calls. Slots before it have no retained product.
Operations count Execute events, tools include technical QA. Independent QA
grades each distinct product once per run. Its time is outside wall and CPU.
An optional exam directory repeats the independent trajectories as counts only.
"""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from bench_playbook import schedule
from cpe.plant import decode, digest, encode, read, require
from cpe.studio.comparison import OPERATING
from study_capacity176 import measure
from study_choices228 import rescore
from study_outcome import receipts
from study_production234 import contrast, profile, summary
from study_production236 import activity
from study_production241 import changes

STYLES = ("baseunit","basealone","basereclaim","baseunitfirst","baseretune","baseifblocked")


def production(row, order, book, calls, grade, scores, objective):
    row.update(seed=objective["seed"],exam_ns=grade["exam_ns"])
    row["resources"].update({k:grade["usage"][k] for k in ("inference_ns","test_ns")})
    profile(order,book,calls,row,scores,objective["limits"])
    changes(row,scores)
    activity(book,row)
    # E224's piece-result nodes describe a different commissioning procedure.
    for field in ("pieces","commissioned","decisions"):
        del row[field]
    trials = row["trials"]
    row["first_product_slot"] = trials[0]["calls"] if trials else None
    products = {}
    for g in grade["grades"].values():
        require(products.setdefault(g["product"],g)==g, "inconsistent duplicate grade")
    for t in trials:
        t["sha256"] = grade["grades"]["trial"+str(t["step"])]["product"]
    row["counts"] = dict(piece_calls=sum(c["node"]=="piece" for c in calls),
                         piece_checks=row["operations"]["duty-check"],
                         trials=len(trials), assemblies=sum(t["route"]=="assemble" for t in trials),
                         trial_passes=sum(t["passed"] for t in trials),
                         qa_products=len(products), qa_passes=sum(g["passed"] for g in products.values()))
    return row


def report(root, exam=None, *, styles=STYLES):
    campaign = decode(read(root/"campaign.json"))
    results = decode(read(root/"results.json"))
    movement = decode(read(root/"movement.json"))
    modes = campaign["modes"]
    require({s+b for s in styles for b in "ab"}==set(modes)==movement.keys()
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
                    job["arms"][mode] = production(row,order,book,calls,grade,scores,obj)
    if exam:
        return dict(orders=orders)
    for job in orders.values():
        arms = job["arms"]
        job["pairs"] = {style+b:{s+b:contrast(arms[s+b],arms[style+b]) for s in styles[:i]}
                        for i,style in enumerate(styles) if i>=2 for b in "ab"}
    totals = {s:summary(orders,s) for s in styles}
    for style,total in totals.items():
        rows = [job["arms"][style+b] for job in orders.values() for b in "ab"]
        counts = Counter()
        for row in rows:
            counts.update(row["counts"])
        total.update(counts=counts,routes=Counter(t["route"] for r in rows for t in r["trials"]))
    return dict(**common,orders=orders,totals=totals)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(report(*map(Path,sys.argv[1:]))))
