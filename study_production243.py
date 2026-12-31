"""Post-seal E243 production and repetition counts.

Run after studio_evidence check and study_movement153. A second argument
(exam directory) repeats the independent trajectories as counts only.
Within one order and arm, compare inferred products, including the first
and rejected proposals. Automatic work is absent from both sides of that
comparison. Equal public reports establish no equivalence on other inputs.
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
from study_production236 import activity, observations
from study_production241 import changes

STYLES = ("baseunit","basealone","basereclaim","basetuned","basepivotwork","basecombined")


def interventions(book, row):
    activity(book,row)
    if not book:
        return
    actions = row["interventions"]
    for d,t in zip(book["attempts"],row["trials"],strict=True):
        if t["route"]=="synthesis":
            actions.append(dict(route=t["route"],step=t["step"],slot=t["calls"],
                                after_trial=t["step"]-1,active=t["base"],product=t["product"],
                                result=observations(d),actual=d.get("actual"),selected=t["selected"],
                                adopted=t["adopted"],retained=row["selected"]==t["step"]))
    actions.sort(key=lambda p:p["step"])
    row["extra"] = [p["step"] for p in actions]


def repetitions(book, row):
    """Store the latest matching trial numbers, independent of retention."""
    texts, reports = {}, {}
    previous, last_call = None, 0
    drafts = book["attempts"] if book else []
    for d,t in zip(drafts,row["trials"],strict=True):
        if t["step"] in row["extra"]:
            t["repetition"] = None
            continue
        slot = row["slots"][t["calls"]-1]
        require(last_call<t["calls"] and slot["state"]=="ok" and slot["node"] in ("draft","retry"),
                "unbound inferred proposal")
        text = texts.get(d["text"])
        refusal = d["screen"]["checked"]==0 and d["screen"]["verdict"]=="Fail"
        eligible = not t["unobserved"] and t["public_passed"]<t["public_cases"]
        match = kind = None
        if eligible:
            # Include every index, case and recorded failure, even when the
            # set of passing cases is unchanged. Keep the full key in memory.
            key = encode(d["trace"]["conditions"])
            match = reports.get(key)
            if match is not None:
                kind = "previous" if match==previous else "earlier"
            reports[key] = t["step"]
        t["repetition"] = dict(text_from=text,public_eligible=eligible,
                               public_from=match,public_repeat=kind,
                               contract_refusal=refusal,refusal_text_repeat=refusal and text is not None)
        previous, last_call = t["step"], t["calls"]
        texts[d["text"]] = previous


def repetition_totals(rows):
    items = [t["repetition"] for r in rows for t in r["trials"] if t["repetition"] is not None]
    kinds = Counter(i["public_repeat"] for i in items)
    return dict(proposals=len(items),text_repeats=sum(i["text_from"] is not None for i in items),
                public_eligible=sum(i["public_eligible"] for i in items),
                public_repeats=kinds["previous"]+kinds["earlier"],
                public_previous=kinds["previous"],public_earlier=kinds["earlier"],
                contract_refusals=sum(i["contract_refusal"] for i in items),
                refusal_text_repeats=sum(i["refusal_text_repeat"] for i in items))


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
                    row.update(seed=seed,exam_ns=grade["exam_ns"])
                    row["resources"].update({k:grade["usage"][k] for k in ("inference_ns","test_ns")})
                    job["arms"][mode] = profile(order,book,calls,row,scores,obj["limits"])
                    changes(row,scores)
                    interventions(book,row)
                    repetitions(book,row)
    if exam:
        return dict(orders=orders)
    for job in orders.values():
        arms = job["arms"]
        job["pairs"] = {style+b:{s+b:contrast(arms[s+b],arms[style+b]) for s in styles[:i]}
                        for i,style in enumerate(styles) if i>=2 for b in "ab"}
    totals = {s:summary(orders,s) for s in styles}
    for style,counts in totals.items():
        rows = [job["arms"][style+b] for job in orders.values() for b in "ab"]
        counts.update(repetitions=repetition_totals(rows),
                      opportunities=Counter(o["decision"] for r in rows for o in r["opportunities"]),
                      issued=Counter(p["route"] for r in rows for p in r["interventions"]),
                      installed=Counter(p["route"] for r in rows for p in r["interventions"] if p["adopted"]))
    return dict(**common,orders=orders,totals=totals)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(*map(Path,sys.argv[1:]))))
