"""Offline check of the handoff change and the accepted use of earlier work."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import desk
from study_outcome import receipts
from study_review282 import summarize


def study(eras=("e286","e287")):
    meta = {}
    matched = []
    setup = {}
    mode, key = "measures","q1"
    for era in eras:
        root = Path("records")/era
        record = decode(read(root/"results.json"))
        o, b, calls = receipts(root,mode,key)
        row = record["arms"][mode][key]
        info = summarize(root,mode,key,row,setup)
        info["source_note"] = any(c["node"]=="report" and desk.source_rows(o) and
                                  desk.source_rows(o) in c["message"]["text"] for c in calls)
        bound = [version({k:c[k] for k in ("node","seed","maximum","device","message","response")})
                 for c in calls if c["node"]!="report"]
        report = next((c for c in calls if c["node"]=="report"),None)
        matched.append(dict(source=version(o), criteria=record["criteria"]["q1.exam.md"],
                            calls=bound, measurement=info.get("measurement"), table=info.get("table"),
                            request=report and version(report["message"]),
                            answer=report and version(report["response"]["text"])))
        meta[era] = info
    a,b = matched
    same = {k:a[k] is not None and a[k]==b[k] for k in a}
    require(same["source"] and same["criteria"], "scope mismatch")
    return dict(runs=meta, same=same, prior_calls=len(a["calls"]), new_calls=len(b["calls"]))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
