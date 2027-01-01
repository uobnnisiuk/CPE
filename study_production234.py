"""Post-seal comparison of historical calls, proposals and actual retentions.

Run after studio_evidence check and study_movement153. Give the records
directory for public analysis, plus the exam directory to repeat independent
trajectories as counts only. Unused call allowance is not an observed saving.
Compare the shorter run to actual controls, including their final deliveries.
"""
from pathlib import Path
import sys
from zipfile import ZipFile

from bench_playbook import schedule
from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.comparison import OPERATING
from study_capacity176 import measure, totals
from study_choices228 import compare, history, rescore
from study_components224 import observations
from study_outcome import receipts

ORDERS = ("q1","q2")
STYLES = ("baseunit","basealone","baselegacy","basereclaim")
EXTRA = ("reclaim","reuse","handover","synthesis")


def profile(order, book, calls, row, scores, limits):
    observations(order,book,row)
    drafts = book["attempts"] if book else []
    measurements, extra = [], []
    for d,t,s in zip(drafts,row["trials"],scores["trials"],strict=True):
        require(t["step"]==s["draft"] and t["selected"]==s["selected"]
                and t["base"]==s["base"] and 1<=t["calls"]<=len(calls),"trial drift")
        conditions = d["trace"]["conditions"]
        measurements.append((set(t["public_ids"]),{c["id"] for c in conditions
                                                    if c["result"]=="unobserved"}))
        t.update(product=version(d["text"]),independent=s["passed"],adopted=t["selected"]==t["step"])
        if t["route"] in EXTRA:
            extra.append(t["step"])
    n = sum(len(a["tests"]) for a in order["api"])
    row.update(progress=history(drafts,measurements,n),extra=extra,
               unused_calls=limits["calls"]-len(calls),slots=[])
    retained = None
    for i,(call,meter) in enumerate(zip(calls,row.pop("calls"),strict=True),1):
        entries = [t for t in row["trials"] if t["calls"]==i]
        if entries:
            retained = row["trials"][entries[-1]["selected"]-1]
        msg,reply = call["message"],call.get("response",{})
        head = msg.get("start","").partition("\n")[0]+"\n"
        target = head[4:-6] if head.startswith("def ") and head.endswith("(xs):\n") else None
        row["slots"].append(dict(meter,message=version(msg),prompt=reply.get("prompt"),
            requested=target or ("all" if call["node"] in ("draft","retry") else None),
            reply=version(reply["text"]) if "text" in reply else None,elapsed_ns=call["elapsed_ns"],
            proposals=[t["step"] for t in entries],selected=retained and retained["step"],
            public=retained["public_passed"] if retained and not retained["unobserved"] else None,
            independent=retained and retained["independent"],
            product=retained and retained["product"]))
    require((retained and retained["step"])==row["selected"],"retained drift")
    last = row["slots"][-1] if row["slots"] else {}
    row.update(public=last.get("public"),independent=last.get("independent"))
    return row


def contrast(control, treatment):
    pair = compare(control,treatment)
    for slot,a,b in zip(pair["by_seed"],control["slots"],treatment["slots"]):
        slot["same_prompt"] = a["prompt"]==b["prompt"] if a["prompt"] and b["prompt"] else None
    omitted = control["resources"]["calls"]-treatment["resources"]["calls"]
    pair.update(fewer_calls=max(omitted,0),additional_calls=max(-omitted,0),
                shorter_after_common=omitted>0 and pair["common_prefix"]==len(treatment["slots"]),
                both_delivered=control["delivered"] and treatment["delivered"])
    return pair


def summary(orders, style):
    rows = [job["arms"][style+b] for job in orders.values() for b in "ab"]
    extra = [t for row in rows for t in row["trials"] if t["step"] in row["extra"]]
    return dict(totals(rows),exam_ns=sum(r["exam_ns"] for r in rows),extra=len(extra),
                adopted=sum(t["adopted"] for t in extra),
                retained_extra=sum(r["selected"] in r["extra"] for r in rows),
                orders_delivered=[k for k,j in orders.items()
                                  if any(j["arms"][style+b]["delivered"] for b in "ab")],
                unused_calls=sum(r["unused_calls"] for r in rows),
                unused_when_delivered=sum(r["unused_calls"] for r in rows if r["delivered"]))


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
    if exam:
        return dict(orders=orders)
    for job in orders.values():
        arms = job["arms"]
        job["pairs"] = {style+b:{s+b:contrast(arms[s+b],arms[style+b]) for s in STYLES[:i]}
                        for i,style in enumerate(STYLES) if i>=2 for b in "ab"}
    return dict(**common,orders=orders,totals={s:summary(orders,s) for s in STYLES})


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(*map(Path,sys.argv[1:]))))
