"""Sealed known panel. The human reading is used for attribution only."""
from pathlib import Path
import sys
from cpe.plant import decode,encode,read,require
from cpe.studio import branching,crosscheck,instruments
from cross_symmetry260 import CASES

ROOT = Path("records/e260")
# docs/e260-reading.md frozen before reading the pilot. Missing effects are
# unsupported, even when one example happens to match.
READING = {
    (251,"q2"):dict(rows=(None,None)),
    (255,"q2"):dict(rows=(None,None),case=("case","same")),
    (257,"q1"):dict(rows=("reverse",None),case=("case","same")),
    (259,"q1"):dict(rows=("same","same"),characters=("reverse","same"),case=("same","same")),
    (259,"q2"):dict(rows=(None,None),characters=("same","same")),
}


def assess(n,key,order,trial,claim,free):
    move = claim["move"] if claim else "none"
    if move=="none":
        return dict(status="abstain")
    reading = READING[n,key].get(move)
    if not reading:
        return dict(status="legality not established")
    effects = [claim["first"],claim["second"]] if free else ["same","same"]
    verdicts = ["withheld" if x=="unknown" else "supported" if x==y else "unsupported"
                for x,y in zip(effects,reading)]
    xs = [t["args"][0] for t in order["api"][0]["tests"]]
    if move=="case" and all(x==x.swapcase() for row in xs for x in row):
        return dict(status="identity",effects=verdicts)
    row = dict(status="reviewed",effects=verdicts)
    if free:
        # Only the case change on sign_text has a supported first claim in the pilot.
        if "supported" in verdicts:
            require((n,key,move)==(257,"q1","case") and verdicts[0]=="supported","reading")
            a,b = order["api"]
            tests = [dict(args=[[x.swapcase() for x in t["args"][0]]],
                          expected=[x.swapcase() for x in t["expected"]]) for t in a["tests"]]
            # Keep the other public endpoint to preserve the original execution contract.
            row["check"] = instruments.incident(dict(order,api=[dict(a,tests=tests),b]),trial["product"])
        return row
    body = trial["product"]
    trace = branching.trace(order,trial["public"])
    draft = dict(trace=trace,units=branching.files(body,trace["calls"]))
    plan = crosscheck.relation(order,crosscheck.changes(order),claim,crosscheck.anchors(order,draft))
    row["plan"] = plan
    if "api" in plan:
        # Legal inputs only. A diagnostic of a false expectation, never a veto.
        row["check"] = instruments.incident(dict(order,api=plan["api"]),body)
    return row


def study():
    stats = {}
    for label in ("pilot","pairs","freedom","ground"):
        series = decode(read(ROOT/(label+".json")))
        results = {}
        for name,entry in series.items():
            n = int(name[1:4])
            key = name[4:6] if len(name)==7 else "q2"
            require((n,key) in CASES,"unlisted order")
            order = decode(read(Path(f"examples/e{n}/{key}.json")))
            results[name] = assess(n,key,order,entry["trial"],entry["proposal"],label=="pilot")
        stats[label]=dict(rows=results,**cost(series))
    series = decode(read(ROOT/"repair.json"))
    stats["repair"] = cost({k:r for k,r in series.items() if "trial" in r})
    return stats


def cost(series):
    return dict(calls=len(series),cpu_ns=sum(r["cpu_ns"] for r in series.values()),
                **{k:sum(r["trial"][k] for r in series.values()) for k in ("input","output","wall_ns")})


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
