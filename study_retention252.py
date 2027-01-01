"""Reuse unmodified historical requests only. A missing call stops the replay."""
from pathlib import Path
import sys

from cpe.plant import encode,read
from cpe.studio.comparison import REGROUP
from study_routes240 import record,receipts,replay


def study():
    out = {}
    for era,key,style in ((224,"q1","unit"),(234,"q1","reclaim"),(245,"q2","reclaim"),
                          (247,"q1","reclaim"),(247,"q2","reclaim"),(251,"q2","reclaim")):
        root = Path(f"records/e{era}")
        for b in "ab":
            for mode in REGROUP:
                row = record(root,key,b,mode,controls=(style,))
                if "missing" not in row:
                    _,_,calls = receipts(root,"base"+style+b,key)
                    book,_ = replay(read(Path("examples")/root.name/(key+".json")),
                                    "base"+mode+b,calls[:len(row["sources"])])
                    row["opportunities"] = [r["value"] for r in book["trial_graph"]["nodes"].values()
                                             if r["kind"]=="opportunity"]
                    row["versions"] = [dict(route=d["plan"]["route"],selected=d["selected"],
                                            passed=d["trace"]["passed"]) for d in book["attempts"]]
                out[f"{era}-{key}-{mode}-{b}"] = row
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
