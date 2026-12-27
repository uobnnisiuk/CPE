"""Check whether estimated use leads to retention, local editing or new work."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from study_outcome import trace,receipts
from study_passages154 import scopes

def study(root):
    arms = decode(read(root/"results.json"))["arms"]
    result = {}
    for key in arms["outcome"]:
        common = []
        rows = {}
        for mode in ("outcome","redirectuse"):
            order,data,calls = receipts(root,mode,key)
            prior = [c for c in calls if c["node"]=="use"]
            common.append([version({k:v for k,v in c.items() if k!="elapsed_ns"})
                           for c in calls[:calls.index(prior[0]) if prior else len(calls)]])
            checks,edits = trace(order,data,calls,arms[mode][key]["grades"])
            rows[mode] = dict(assessments=checks,
                 proposed=[(r["observation"] or {}).get("action") for r in checks],
                 edits=edits,scopes=scopes(order,data,calls))
        require(common[0]==common[1],"unmatched initial production")
        result[key]=dict(common_calls=len(common[0]),arms=rows)
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path("records/e164"))))
