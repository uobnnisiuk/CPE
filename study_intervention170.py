"""No trial input. Replay historical mixed cases; optionally measure on sealed exams."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require
from cpe.studio import branching, instruments, interventions as partial
from studio_evidence import snapshot
from study_movement153 import outcomes
from study_outcome import receipts
from study_parts168 import study


def pairs():
    for row in decode(read(Path("records/e168/partial.json")))["mixed"]:
        yield tuple(row[k] for k in ("era","mode","key","draft"))
    for mode in ("renewlong","comparelong"):
        for d in receipts(Path("records/e169"),mode,"q1")[1]["attempts"]:
            if d["added"] and d["lost"]:
                yield "e169",mode,"q1",d["number"]
    for key in ("r1","r2"):
        yield "e168","isolateunit",key,2


def examine(era,mode,key,index,private):
    root = Path("records")/era
    pins = decode(read(root/"results.json"))
    require(digest(read(root/(mode+".zip")))==pins["archives"][mode],"archive binding")
    order,data,_ = receipts(root,mode,key)
    donor = data["attempts"][index-1]
    base = data["attempts"][donor["base"]-1]
    before, after = (set(d["trace"]["passed"]) for d in (base,donor))
    gained = after-before
    inside = era=="e168"
    if inside:
        slices = study(order,dict(attempts=[base,donor]))[-1]
        require(slices["gains"] and slices["losses"],"not a mixed sequence")
        gained = set(i for i,_ in slices["gains"])
    else:
        require(gained and before-after and donor["selected"]==base["number"],"not a mixed rejection")
    result = dict(era=era,mode=mode,key=key,base=base["number"],donor=index,
                  before=sorted(before),after=sorted(after),interventions=[])
    if inside:
        result.update(inside={k:slices[k] for k in ("gains","losses","unpaired")})
    selected = None
    for edit,text in partial.interventions(order,base,donor,gained):
        view = branching.trace(order,instruments.incident(order,text))
        observed = all(r["result"]!="unobserved" for r in view["conditions"])
        now = set(view["passed"])
        row = dict(**edit,source=digest(text.encode()),public=sorted(now) if observed else None)
        ok = observed and now>before and bool(now & gained)
        if inside:
            ok = False
            if observed and now>=before:
                delta = study(order,dict(attempts=[base,dict(donor,text=text)]))[-1]
                row["inside"] = {k:delta[k] for k in ("gains","losses","unpaired")}
                ok = (any(t in slices["gains"] for t in delta["gains"])
                      and not delta["losses"] and not delta["unpaired"])
        row.update(combined=ok)
        result["interventions"].append(row)
        if ok and not selected:
            selected = text
            result["first"] = len(result["interventions"])
    if private and selected:
        tests = decode(snapshot(private/era/"exam",pins["criteria"])[key+".exam.json"])
        old,other,new = [outcomes(order,s,tests) for s in (base["text"],donor["text"],selected)]
        if None not in (old,other,new):
            result["independent"] = dict(total=sum(map(len,tests.values())),
                base=len(old),donor=len(other),combined=len(new),gained=len(new-old),
                lost=len(old-new),donor_gain=len(other-old),reproduced=len((other-old)&new))
    return result


if __name__=="__main__":
    private = Path(sys.argv[1]) if len(sys.argv)>1 else None
    sys.stdout.buffer.write(encode([examine(*args,private) for args in pairs()]))
