"""Post-seal edit opportunity, with new blind review. No dispatch or feedback."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, save_new, version
from cpe.studio import purpose, use
from cross_e108 import trial
from exam_studio import evaluate
from study_outcome import receipts
from studio_evidence import decide, label, opinions, snapshot
import panel134


ROOT = Path("records/e154")
SOURCE = Path("examples/e154")


def samples(previous=None, *, produce=False):
    require(produce == (previous is None), "no resampling during replay")
    results = {}
    for row in decode(read(SOURCE/"manifest.json"))["orders"]:
        key = row["key"]
        order,data,_ = receipts(ROOT,"retaintext",key)
        other,control,_ = receipts(ROOT,"outcome",key)
        base = data["first"]
        require(other==order==decode(read(SOURCE/(key+".json"))) and
                base==control["first"]==control["current"]==data["current"]
                and len(purpose.numbered(order,base))>1, "unmatched first drafts")
        note = "No assessment supplied. Check the original request and sources."
        for arm,message in (("rewrite",use.compose(order,note,"")),
                            ("range",use.revise(order,base,note,""))):
            name = key+"-"+arm
            prior = None if produce else previous[name]
            require(produce or isinstance(prior,dict),"missing sample")
            apply = (lambda reply: use.apply(order,base,reply)) if arm=="range" else None
            results[name] = trial(encode(order),name,(message,74),prior,
                                  record_unusable=True,maximum=840,assemble=apply)
            if produce:
                print("closed",name,flush=True)
    return results


def grade(root, rows, action):
    panel134.ROOT, panel134.SOURCE = root, SOURCE
    pins = decode(read(ROOT/"results.json"))["criteria"]
    exams = snapshot(root/"exam",pins)
    inputs, packets = {}, {}
    for name,row in rows.items():
        key = name.split("-")[0]
        raw = inputs[key] = read(SOURCE/(key+".json"))
        text = row["product"]
        packets[label(key,raw,text,pins)] = dict(input=decode(raw),product=text,
                                                 rubric=exams[key+".exam.md"].decode())
    if action=="blind":
        save_new(root/"blind.json",encode(packets))
        panel134.publish({"panel.json":panel134.mix()[0]})
        return
    require(decode(read(root/"blind.json"))==packets,"changed display")
    review = panel134.split(*panel134.mix())
    if action=="seal":
        panel134.publish(review)
    for name,value in review.items():
        require(decode(read(root/name))==value,"changed review")
    votes = opinions(root/"exam",close=action=="seal")
    outcomes = {}
    for name,row in rows.items():
        key = name.split("-")[0]
        raw = inputs[key]
        verdict = decide(decode(raw),key,row["product"],exams,pins,votes,raw,packets)
        outcomes[name] = dict(verdict,available=bool(row["product"]),
                              tokens=row["input"]+row["output"],wall_ns=row["wall_ns"])
    return dict(scores=review["calibration-results.json"]["scores"],
                sealed=[version(v) for v in votes],results=outcomes)


if __name__=="__main__":
    cmd,*args = sys.argv[1:]
    path = ROOT/"opportunity.json"
    if cmd=="generate":
        dest = Path(args[0])
        require(not dest.exists(),"existing record")
        save_new(dest,encode(samples(produce=True)))
    else:
        require(cmd in ("blind","seal","check"),"action")
        rows = decode(read(path))
        require(samples(rows)==rows,"changed diagnostic")
        if args:
            report = grade(Path(args[0]),rows,cmd)
            if report is not None:
                sys.stdout.buffer.write(encode(report))
        else:
            require(cmd=="check","review root missing")
            outcomes = decode(read(ROOT/"opportunity-review.json"))["results"]
            require(outcomes.keys()==rows.keys(),"changed cohort")
            for name,row in rows.items():
                key = name.split("-")[0]
                order = decode(read(SOURCE/(key+".json")))
                technical = evaluate(order,row["product"])
                votes = outcomes[name]["votes"]
                require(len(votes)==2 and all(type(v) is bool for v in votes),
                        "invalid votes")
                expected = dict(technical=technical,product=digest(row["product"].encode()),
                                votes=votes,passed=technical["verdict"]=="Review" and all(votes),
                                available=bool(row["product"]),tokens=row["input"]+row["output"],
                                wall_ns=row["wall_ns"])
                require(encode(expected)==encode(outcomes[name]),"unbound outcome")
