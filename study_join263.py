"""Post hoc only. Can the two observations inform a real existing transfer?"""
from pathlib import Path
import sys
from cpe.plant import decode,encode,read,require,version
from cpe.studio import branching,instruments,salvage
from cpe.studio.work import content
from cross_after263 import ROOT,score


def study():
    order = decode(read(Path("examples/e263/q1.json")))
    variants = decode(read(ROOT/"boundary.json"))
    attempts = decode(read(ROOT/"after.json"))
    rows = {}
    def draft(t):
        text = t["product"]
        require(instruments.incident(order,text)==t["public"],"unverified branch")
        trace = branching.trace(order,t["public"])
        return dict(text=text,screen=t["public"],trace=trace,units=branching.files(text,trace["calls"]))
    def record(label,parents,op,raw):
        text = content(raw,order)
        item = dict(product=text,public=instruments.incident(order,text))
        d = draft(item)
        rows[label] = dict(parents=[version(p["text"]) for p in parents],operation=op,
                           passed=d["trace"]["passed"],trial=item)
        return d
    for k,row in attempts.items():
        b = k[0]
        source = draft(variants[b+"-interface"]["trial"])
        donor = draft(row["trial"])
        if not salvage.observed(donor):
            option = salvage.alternative(order,donor,True)
            if not option:
                continue
            donor = record(k+"-recovered",[donor],*option)
        if salvage.observed(source) and salvage.observed(donor):
            option = next(salvage.joins(order,source,donor),None)
            if option:
                record(k+"-joined",[source,donor],*option)
    return rows


if __name__=="__main__":
    rows = study()
    sys.stdout.buffer.write(encode(score(rows,Path(sys.argv[1])) if sys.argv[1:] else rows))
