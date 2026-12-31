"""Historical opportunity for inspecting name collisions. No synthesis or release."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require
from study_recover232 import evaluate,receipts,route,salvage,separate


def study():
    cohort = decode(read(Path("records/e231/visibility.json")))["rows"]
    rows = {}
    total = 0
    for name in sorted(cohort):
        era,mode,q = name.split("/")
        order,book,_ = receipts(Path("records")/era,mode,q)
        drafts = book["attempts"]
        total += len(drafts)
        flagged = [d["number"] for d in drafts if d["screen"]["errors"]==["ValueError function reference"]]
        if not flagged:
            continue
        observable = salvage.observed(drafts[drafts[-1]["selected"]-1])
        row = rows[name] = dict(flagged=flagged,observable=observable,methods={})
        for label,converter in (("original",None),("single",salvage.unshadow),("nested",separate)):
            if observable:
                trials = route(order,drafts,converter)
            else:
                trials = []
                if converter:
                    for d in drafts:
                        op = next(converter(order,d),None)
                        if op:
                            edit,source = op
                            result = evaluate(order,source)
                            trials.append(dict(action="local",source=d["number"],edit=edit,
                                body=result["text"],observed=salvage.observed(result),
                                public=result["trace"]["passed"],take=False))
                            break
            row["methods"][label] = trials
    return dict(cohort=len(cohort),attempts=total,rows=rows)


def score(selected,exams):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    rows = {}
    for name,row in selected["rows"].items():
        era,mode,q = name.split("/")
        root = Path("records")/era
        order,book,_ = receipts(root,mode,q)
        pins = decode(read(root/"results.json"))["criteria"]
        cases = decode(snapshot(exams/era/"exam",pins)[q+".exam.json"])
        def hits(body):
            v = outcomes(order,body,cases)
            return None if v is None else len(v)
        rows[name] = dict(before=hits(book["current"]),methods={
            k:[hits(t["body"]) for t in trials] for k,trials in row["methods"].items()})
    return rows


if __name__=="__main__":
    result = study()
    if sys.argv[1:]:
        pin,exams = map(Path,sys.argv[1:])
        require(read(pin)==encode(result),"changed cohort")
        result = score(result,exams)
    sys.stdout.buffer.write(encode(result))
