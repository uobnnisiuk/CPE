"""Assisted after production. No target names, event values or private tests in selection."""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, bridge, instruments
from cpe.studio.segments import candidates, render
from cross_bind222 import ROOT, task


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
