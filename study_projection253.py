"""Post-seal assistance only. Keep the producer, change both delivery boundaries."""
from pathlib import Path
import sys

from cpe.plant import decode,digest,encode,read,require
from cpe.studio import folding,instruments,salvage
from study_outcome import receipts

ROOT = Path("records/e253")


def diagnostic():
    results = {}
    for key in ("q1","q2"):
        for b in "ab":
            mode = "basepairwork"+b
            order,book,calls = receipts(ROOT,mode,key)
            d = book["attempts"][1]
            body = calls[1]["message"]["start"]+calls[1]["response"]["text"]
            require(d["calls"]==2 and d["text"]==folding.project(order,body),
                    "projection not from the second call")
            note = results[key+"-"+b] = dict(original=digest(d["text"].encode()),slot=2)
            if not salvage.observed(d):
                note.update(action="unobserved")
                continue
            require("lists of integers" in order["request"] and
                    all(type(t["expected"]) is list for a in order["api"] for t in a["tests"]) and
                    all(t["result"].endswith(" actual=tuple") for t in d["trace"]["conditions"]),
                    "no evidence for both boundaries")
            text = body
            for index,api in enumerate(order["api"]):
                text += f'\ndef {api["name"]}(xs):\n    return list(part_1(xs)[{index}])\n'
            report = instruments.incident(order,text)
            note.update(action="list at receivers",body=digest(body.encode()),source=text,
                        product=digest(text.encode()),public=report)
    return results


def score(fixed,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    bank = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    summary = {}
    for label,row in fixed.items():
        if "source" not in row:
            continue
        key,b = label.split("-")
        order,book,_ = receipts(ROOT,"basepairwork"+b,key)
        cases = decode(bank[key+".exam.json"])
        old,new = (outcomes(order,src,cases) for src in (book["attempts"][1]["text"],row["source"]))
        require(old is not None and new is not None,"unobserved")
        summary[label] = dict(total=sum(map(len,cases.values())),before=len(old),after=len(new),
                              added=len(new-old),lost=len(old-new))
    return summary


if __name__=="__main__":
    rows = diagnostic()
    if len(sys.argv)>1:
        require(encode(rows)==read(ROOT/"projection.json"),"diagnostic drift")
        rows = score(rows,Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(rows))
