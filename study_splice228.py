"""Post-audit counterfactual. Only public evidence can nominate a definition."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, instruments, interventions
from study_outcome import receipts


def observed(draft):
    trace = draft["trace"]
    return (trace["calls"] and not any(g["uses"] for g in trace["calls"].values())
            and all(r["result"]!="unobserved" for r in trace["conditions"]))


def alternatives(order, drafts):
    if not drafts:
        return
    base = drafts[drafts[-1]["selected"]-1]
    if not observed(base):
        return
    before = set(base["trace"]["passed"])
    for other in drafts:
        if other["number"]==other["selected"] or not observed(other):
            continue
        donor = set(other["trace"]["passed"])
        for api in order["api"]:
            name = api["name"]
            ids = {t["id"] for t in base["trace"]["conditions"] if t["name"]==name}
            if not (donor & ids) > (before & ids):
                continue
            source = interventions.transfer(order,base,other,[name])
            trace = branching.trace(order,instruments.incident(order,source))
            passed = set(trace["passed"])
            yield dict(held=base["number"], donor=other["number"], target=name,
                       candidate=version(source), passed=sorted(passed),
                       gained=sorted(passed-before), lost=sorted(before-passed),
                       complete=bool(trace["calls"]) and all(
                           t["result"]!="unobserved" for t in trace["conditions"])), source


def together(order, drafts, singles):
    donors = {}
    for item in singles:
        donors.setdefault(item["target"],item["donor"])
    if len(donors)<2:
        return
    held = drafts[-1]["selected"]
    base = drafts[held-1]
    # Only the public definitions are used. alternatives already ruled out
    # dependencies. Revalidate the entire assembled source under the same DAG.
    pool = dict(base["units"])
    for name,index in donors.items():
        pool[name] = drafts[index-1]["units"][name]
    source = interventions.transfer(order,dict(base,units=pool),base,[])
    trace = branching.trace(order,instruments.incident(order,source))
    yield dict(held=held,donors=donors,candidate=version(source),passed=trace["passed"],
               complete=bool(trace["calls"]) and all(
                   t["result"]!="unobserved" for t in trace["conditions"])),source


def study(root, exam=None, *, joint=False):
    label = "joint" if joint else "splice"
    if joint:
        singles = decode(read(root/"splice.json"))
    if exam:
        from studio_evidence import snapshot
        from study_movement153 import outcomes
        pins = decode(read(root/"results.json"))["criteria"]
        tests = decode(snapshot(exam,pins)["q1.exam.json"])
        fixed = decode(read(root/(label+".json")))
    report = {}
    for mode in decode(read(root/"campaign.json"))["modes"]:
        order,book,_ = receipts(root,mode,"q1")
        drafts = book["attempts"] if book else []
        rows = list(alternatives(order,drafts))
        if joint:
            require(singles[mode]==[r for r,_ in rows],"changed nominations")
            rows = list(together(order,drafts,singles[mode]))
        report[mode] = [r for r,_ in rows]
        if not exam:
            continue
        require(report[mode]==fixed[mode], "public candidates changed")
        if not rows:
            continue
        earlier = {d["number"]:outcomes(order,d["text"],tests) for d in drafts}
        require(None not in earlier.values(), "unobserved prior")
        seen = set().union(*earlier.values())
        for row,source in rows:
            actual = outcomes(order,source,tests)
            require(actual is not None, "unobserved splice")
            row["hits"] = len(actual)
            row["new"] = len(actual-seen)
            if joint:
                row["union_missed"] = len(seen-actual)
            for key in (("held",) if joint else ("held","donor")):
                old = earlier[row[key]]
                row[key+"_delta"] = dict(gained=len(actual-old),lost=len(old-actual))
    return report


if __name__=="__main__":
    args = sys.argv[1:]
    joint = args[0]=="--joint"
    sys.stdout.buffer.write(encode(study(*map(Path,args[1:] if joint else args),joint=joint)))
