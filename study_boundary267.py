"""Small G1 contrasts on sealed versions. Neither production nor acceptance."""
from pathlib import Path
import sys
from cpe.generative.worker import exact
from cpe.plant import decode,encode,read,require
from cpe.studio import crosscheck,salvage
from study_outcome import receipts


def study():
    rows = {}
    for k,tests in (
        ("q1",[(["Ada 2","Ada 3"],[],[3,0,0]),(["Ada 2","Ben 2"],["Ada"],[0,2,0]),
               (["Ada 2","Ben 3"],[],[2,3,0])]),
        ("q2",[(["A"],[11],[1]),(["AA9"],[21],[1]),(["KQ3"],[23],[])])):
        for b in "ab":
            mode = "baseremainder"+b
            order,book,_ = receipts(Path("records/e267"),mode,k)
            require(order==decode(read(Path("examples/e267",k+".json"))),"order")
            d = next(t for t in book["attempts"] if salvage.observed(t))
            view = dict(order,api=[dict(a,tests=[dict(args=[xs]) for xs,_,_ in tests])
                                   for a in order["api"]])
            evidence = crosscheck.sample(view,d["text"])
            require(len(evidence["rows"])==len(tests),"partial observation")
            for row,(xs,left,right) in zip(evidence["rows"].values(),tests,strict=True):
                require(row["xs"]==xs,"changed probe")
                row["expected"] = {a["name"]:y for a,y in zip(order["api"],(left,right),strict=True)}
                row["pass"] = {s:exact(row["outputs"][s],v) for s,v in row["expected"].items()}
            rows[k+b] = dict(step=d["number"],public=d["trace"]["passed"],sample=evidence)
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
