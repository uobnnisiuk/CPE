"""Separate lack of a trigger from unsuccessful revision. Offline receipts only."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from study_outcome import trace,receipts


def study(root):
    arms = decode(read(root/"results.json"))["arms"]
    result = {}
    for key in arms["outcome"]:
        common = []
        rows = {}
        for mode in ("outcome","retaintext"):
            order,data,calls = receipts(root,mode,key)
            prior = [c for c in calls if c["node"]=="use"]
            common.append([version({k:v for k,v in c.items() if k!="elapsed_ns"})
                           for c in calls[:calls.index(prior[0])+1 if prior else len(calls)]])
            checks,edits = trace(order,data,calls,arms[mode][key]["grades"])
            rows[mode] = dict(assessments=len(checks),
                 proposed=[(r["observation"] or {}).get("action") for r in checks],
                 edits=edits)
        require(common[0]==common[1],"unmatched initial production or assessment")
        result[key]=dict(common_calls=len(common[0]),arms=rows)
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path("records/e154"))))
