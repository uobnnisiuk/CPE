"""Historical whole versions only. A spare inference can still lack a tool or a version."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,version
from cpe.studio import salvage
from study_outcome import receipts

STYLES = ("baseunit","basealone","basereclaim","basepairwork","baseretune")


def histories():
    for n in range(234,264):
        root = Path(f"records/e{n}")
        if not (root/"basereclaima.zip").is_file():
            continue
        results = decode(read(root/"results.json"))
        for mode,work in results["arms"].items():
            if mode[:-1] not in STYLES:
                continue
            for k in work:
                o,m,c = receipts(root,mode,k)
                yield f"e{n}-{mode}-{k}",o,m["attempts"] if m else [],c


def census():
    rows = {}
    for key,o,drafts,c in histories():
        reasons = []
        for d in drafts:
            report = d["screen"]
            if report["checked"] or report["verdict"]!="Fail" or d["trace"]["calls"]:
                continue
            i = d["number"]
            recovered = (i<len(drafts) and drafts[i]["plan"]["route"]=="reclaim"
                         and drafts[i]["calls"]==d["calls"])
            reasons.append(dict(step=i,route=d["plan"]["route"],slot=d["calls"],
                later=len(c)-d["calls"],error=report["errors"][0][:70],source=version(d["text"]),
                recovered=recovered,observed=recovered and salvage.observed(drafts[i])))
        rows[key]=dict(calls=len(c),versions=len(drafts),refusals=reasons)
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(census()))
