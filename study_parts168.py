"""Post-seal only. Recover positional differences hidden inside whole-list failures."""
from functools import lru_cache
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from cpe.studio import lab_worker
from study_outcome import receipts


@lru_cache(None)
def run(text,name,xs):
    return lab_worker.run({"product.py":text},name,list(xs),trace=False)


def align(name,xs,value):
    if type(value) is not list or not all(type(x) is int for x in value):
        return None
    # A list of frame indices needs a common time axis, not a positional zip.
    if name=="held_frames":
        if value!=sorted(set(value)) or any(not 1<=x<=len(xs) for x in value):
            return None
        return [i in value for i in range(1,len(xs)+1)]
    require(name in ("snapped_angles","turn_amounts","screen_positions"),"unknown alignment")
    return value if len(value)==len(xs) else None


def study(order,book):
    cases = [(a["name"],t["args"][0],t["expected"]) for a in order["api"] for t in a["tests"]]
    products, result = {}, []
    for d in book["attempts"]:
        gains,losses,unknown,actuals = [],[],[],[]
        prior = products.get(d["base"])
        for i,(name,xs,y) in enumerate(cases,1):
            r = run(d["text"],name,tuple(xs))
            value = r.get("value") if r["ok"] else None
            actuals.append(value)
            if not prior:
                continue
            want = align(name,xs,y)
            before = align(name,xs,prior[i-1])
            after = align(name,xs,value)
            if before is None or after is None:
                unknown.append(i)
                continue
            for j,(a,b,c) in enumerate(zip(before,after,want,strict=True),1):
                if (a==c)!=(b==c):
                    (gains if b==c else losses).append([i,j])
        products[d["number"]] = actuals
        result.append(dict(draft=d["number"],base=d["base"],selected=d["selected"],
                      public_outputs=actuals,gains=gains,losses=losses,unpaired=unknown))
    return result


def report():
    root = Path("records/e168")
    arms = decode(read(root/"results.json"))["arms"]
    return {m:{k:study(*receipts(root,m,k)[:2]) for k in rows} for m,rows in arms.items()}


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
