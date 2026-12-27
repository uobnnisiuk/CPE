"""Post-seal sensitivity check on the released E160 library. No private tests."""
from collections import Counter
from itertools import product
from pathlib import Path
import sys

from cpe.plant import encode, require, version
from study_movement153 import outcomes
from study_outcome import receipts


def cases():
    # Vary the colours in the short, post-seal probes. No general-purpose oracle.
    colours = range(1,10)
    for x,y in product(colours, repeat=2):
        yield "two_deletions",[x,-x,y,-y],[],[1,1]
        if x!=y:
            yield "other_at_end",[x,y,-x],[y],[1]
        else:
            yield "miss_after_removal",[x,-x,-x],[],[1,0]
            yield "undo_add",[x,0],[],[]


def diagnose():
    order,material,_ = receipts(Path("records/e160"),"learnlong","g2")
    groups,xs,states,events = zip(*cases())
    bank = {key:[dict(args=[arg],expected=value) for arg,value in zip(xs,ys)]
            for key,ys in (("final_strip",states),("removal_positions",events))}
    labels = [a["name"]+"/"+group for a in order["api"] for group in groups]
    result = dict(groups=Counter(labels),probes=version(bank),trials=[])
    previous = {}
    for d in material["attempts"]:
        hits = outcomes(order,d["text"],bank)
        require(hits is not None and hits==outcomes(order,d["text"],bank),"inconclusive sample")
        base = previous.get(d["base"])
        previous[d["number"]] = hits
        row = dict(number=d["number"],base=d["base"],product=version(d["text"]),
                   passed=Counter(labels[i-1] for i in hits))
        if base is not None:
            row.update(gained=Counter(labels[i-1] for i in hits-base),
                       lost=Counter(labels[i-1] for i in base-hits))
        result["trials"].append(row)
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(diagnose()))
