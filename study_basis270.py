"""Reconcile historical duty reports, public choices and final source attribution."""
from collections import Counter
from pathlib import Path
import sys

from check_duties251 import tracked
from cpe.plant import decode,encode,read,require
from study_flow270 import ROOT,flow,receipts,survey


def check():
    panel = survey()
    require(encode(panel)==read(ROOT/"panel.json"),"wrong opportunity panel")
    groups = {}
    for label,job in panel.items():
        n,k,b = label.split("-")
        root = Path("records/e"+n)
        m = job["original"]
        actual = tracked(root,m,k)
        require(actual==decode(read(root/"duties.json"))[m][k],"duty ledger changed")
        trace = flow(*receipts(root,m,k))
        grade = decode(read(root/"results.json"))["arms"][m][k]
        for a,r in zip(actual["roles"],trace["roles"],strict=True):
            require((a["target"],a["kept"],a["slot"],a["public"])==
                    (r["name"],r["taken"],r["slot"],r["passed"]),"event mismatch")
            group = "initial" if not r["repeat"] else r["partner"]
            tally = groups.setdefault(group,Counter())
            tally.update(dict(calls=1,observed=int(r["passed"] is not None),
                              delivered=int(r["final"] and bool(grade["file"]))))
            for key in ("taken","held","joined","identified","final"):
                tally[key] += int(r[key])
    return groups


if __name__=="__main__":
    sys.stdout.buffer.write(encode(check()))
