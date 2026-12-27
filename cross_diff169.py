"""Restore only the omitted, order-local diffs from the two mixed proposals."""
from difflib import unified_diff
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, save_new
from cpe.studio import branching, construct
from cross_e108 import trial
from exam_studio import evaluate
from studio_evidence import snapshot
from study_movement153 import outcomes
from study_outcome import receipts

ROOT = Path("records/e169")


def context(n):
    order,book,calls = receipts(ROOT,"comparelong","q1")
    items = book["attempts"]
    require([d["number"] for d in items if d["added"] and d["lost"]]==[12,15],"scope")
    base,alt = items[4],items[n-2]
    call = calls[n-1]
    packet = construct.comparison_prompt(base,base,alt)
    require(alt["base"]==alt["selected"]==items[n-1]["base"]==5
            and call["seed"]==70+n and call["maximum"]==1600
            and call["message"]["text"].endswith(packet)
            and "Last change" not in packet,"different comparison")
    delta = "".join(unified_diff(base["text"].splitlines(True), alt["text"].splitlines(True),
                                 "before","proposed",n=1))
    require(len(delta)=={13:1417,16:3097}[n],"unexpected diff")
    msg = dict(call["message"])
    msg["text"] += "\nLast change (possibly rejected):\n"+delta.replace("<|","< |")
    return order,base,alt,msg


def sample(n,record=None):
    order,_,_,msg = context(n)
    return trial(encode(order),"complete"+str(n),(msg,70+n),record,
                 record_unusable=True,maximum=1600)


def report(records,exam):
    pins = decode(read(ROOT/"results.json"))
    require(digest(read(ROOT/"comparelong.zip"))==pins["archives"]["comparelong"]
            and records.keys()=={"13","16"},"changed campaign")
    tests = decode(snapshot(exam,pins["criteria"])["q1.exam.json"]) if exam else None
    summary = {}
    for key,record in records.items():
        n = int(key)
        order,base,alt,_ = context(n)
        require(sample(n,record)==record,"replay")
        trace = branching.trace(order,record["public"])
        passed = set(trace["passed"])
        before = set(base["trace"]["passed"])
        result = dict(passed=sorted(passed),retained=before<=passed,
                      recovered=sorted(passed & set(alt["added"])))
        if tests:
            result["technical"] = evaluate(order,record["product"],tests)
            then = outcomes(order,base["text"],tests)
            after = outcomes(order,record["product"],tests)
            donor = outcomes(order,alt["text"],tests)
            if donor is not None and after is not None:
                result["vs_donor"] = dict(gained=len(after-donor),lost=len(donor-after))
            if then is not None and after is not None:
                result["independent"] = dict(before=len(then),after=len(after),
                          gained=len(after-then),lost=len(then-after),total=sum(map(len,tests.values())))
        summary[key] = result
    return dict(records=records,summary=summary)


if __name__=="__main__":
    cmd,path,*args = sys.argv[1:]
    path = Path(path)
    if cmd=="generate":
        require(not args and not path.exists(),"one call")
        save_new(path,encode(sample(int(path.name))))
    elif cmd=="grade":
        rows = {k:decode(read(path/k)) for k in ("13","16")}
        save_new(Path(args[1]),encode(report(rows,Path(args[0]))))
    else:
        require(cmd=="check","command")
        saved = decode(read(path))
        rebuilt = report(saved["records"],Path(args[0]) if args else None)
        require(saved["summary"].keys()==rebuilt["summary"].keys() and
                all(saved["summary"][k].get(f)==v for k,s in rebuilt["summary"].items()
                    for f,v in s.items()),"changed findings")
        sys.stdout.buffer.write(encode(saved))
