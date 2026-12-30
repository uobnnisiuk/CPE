"""Assisted after production. No target names, event values or private tests in selection."""
from collections import Counter
from itertools import product
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, bridge, instruments, intervals, projection
from cross_bind222 import ROOT, task


def segments(events, mask, mode):
    if mode=="run":
        return intervals.groups(events,mask)
    groups = []
    pending = []
    for i,(k,row) in enumerate(events):
        if row["i"]==0:
            pending = []
        cut = mask & (1<<i)
        if mode=="before" and cut and pending:
            groups.append((k,pending))
            pending = []
        pending.append(row)
        last = i+1==len(events) or events[i+1][0]!=k
        if (mode!="before" and cut) or (last and mode!="closed"):
            groups.append((k,pending))
            pending = []
    return groups


def candidates(job):
    events = list(projection.rows(job))
    predicates = list(projection.guards(events))
    wanted = [e["needed"] for e in job["examples"]]
    sizes = [i for i,ys in enumerate(wanted) for _ in ys]
    for mode,(mask,cut,fields) in product(("run","before","closed","after"),predicates):
        groups = segments(events,mask,mode)
        if [i for i,_ in groups]!=sizes:
            continue
        for flags,guard,used in predicates:
            if not (fields|used).intersection(("now","prior","floor","peak")):
                continue
            values = {(k,r["i"]):(flags>>i)&1 for i,(k,r) in enumerate(events)}
            observed = [[] for _ in wanted]
            for k,block in groups:
                observed[k].append(sum(values[k,r["i"]] for r in block))
            if observed==wanted:
                yield dict(mode=mode,cut=cut,guard=guard)


def render(job,edit):
    # The two predicates come only from projection.guards (no untrusted text).
    expr = "(1 if "+edit["cut"]+" else 0, 1 if "+edit["guard"]+" else 0)"
    code = projection.render(dict(job,emit=expr))
    mode = edit["mode"]
    body = code.removesuffix("    return out\n")
    require(body!=code,"projection template changed")
    body += "    totals = []\n    part = []\n    for pair in out:\n"
    if mode=="run":
        body += ("        if pair[0]:\n            part.append(pair[1])\n"
                 "        elif part:\n            totals.append(sum(part))\n            part = []\n")
    else:
        close = "            totals.append(sum(part))\n            part = []\n"
        if mode=="before":
            body += "        if pair[0] and part:\n"+close
        body += "        part.append(pair[1])\n"
        if mode!="before":
            body += "        if pair[0]:\n"+close
    if mode!="closed":
        body += "    if part:\n        totals.append(sum(part))\n"
    return body+"    return totals\n"


def collect(exam=None):
    o = decode(read(Path("examples/e222/q1.json")))
    provider,source,target,_,_ = task(o,decode(read(ROOT/"early.json")))
    job = bridge.aligned(o,provider,target)
    rows = job["examples"]
    solutions = list(candidates(job))
    holdouts = []
    linked = {}
    def exercise(edit):
        key = version(edit)
        if key not in linked:
            text = source+"\n"+render(job,edit)
            check = instruments.incident(o,text)
            linked[key] = dict(implementation=text,public=branching.trace(o,check)["passed"],
                               product=version(text))
        return linked[key]
    for i in range(len(rows)):
        train = dict(job,examples=rows[:i]+rows[i+1:])
        fitted = list(candidates(train))
        # The original predicate generator omits masks constant on its evidence.
        # Fitted masks stay nonconstant when adding the held-out row.
        # Intersection with the full fit tests prediction on public I/O,
        # independently of validating linked code for surviving hypotheses.
        for edit in fitted:
            trial = exercise(edit)
            require((len(trial["public"])==sum(len(a["tests"]) for a in o["api"])) ==
                    (edit in solutions),"predicate did not transfer to the implementation")
        holdouts.append(dict(held=i+1,fit=len(fitted),modes=Counter(x["mode"] for x in fitted),
                             actual=[dict(rule=x,public=exercise(x)["public"]) for x in fitted],
                             retained=[x for x in fitted if x in solutions]))
    products = [exercise(edit) for edit in solutions]
    result = dict(holdouts=holdouts,solutions=solutions,products=products,linked=len(linked))
    if exam:
        from study_movement153 import outcomes
        from studio_evidence import snapshot
        cases = decode(snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])["q1.exam.json"])
        for r in result["products"]:
            hits = outcomes(o,r["implementation"],cases)
            r["independent"] = len(hits) if hits is not None else None
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(collect(Path(sys.argv[1]) if len(sys.argv)>1 else None)))
