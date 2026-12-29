"""Post-selection probes on known orders. Reads public products only."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import instruments, salvage
from study_outcome import receipts
from study_salvage204 import samples, screen


def report():
    data = decode(read(Path("records/e204/plans.json")))
    bindings = {}
    for era,key,mode,order,book in samples():
        if era!="e202" or not mode.startswith("baseemit") or key!="q1":
            continue
        # Force both positional permutations. Which ones are compatible with
        # the retained product? No output labels enter the search.
        rows = []
        for edit,source in salvage.bindings(order,book[-1]):
            donor = screen(order,source,len(book)+1)
            kept = book[book[-1]["selected"]-1]
            plans = list(salvage.joins(order,kept,donor))
            rows.append(dict(action=edit,public=donor["trace"]["passed"],
                       combined=[screen(order,s,1)["trace"]["passed"] for _,s in plans]))
        require(len(rows)==2,"missing permutation")
        bindings[mode]=rows
    order,book,_ = receipts(Path("records/e190"),"baseunita","q2")
    # One day with seven cycles. P P P P F P P. Six paid, one daily rebate.
    values = dict(paid_cycles=[6],bill_cents=6*250-50)
    probe = dict(order,api=[dict(a,tests=[dict(args=[[7]],expected=values[a["name"]])])
                            for a in order["api"]])
    sources = [book["current"]]+[d["text"] for d in data["e190/q2/baseunita"]["extra"]]
    return dict(permutations=bindings,day=[dict(product=version(t),test=instruments.incident(probe,t))
                                      for t in sources])


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
