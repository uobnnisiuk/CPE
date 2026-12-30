"""Post-hoc rejection using only a source-justified single foreign event."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from study_scope218 import BADGE, LAP, ROOT, sample
from study_outcome import receipts


def compare():
    o,_,_ = receipts(ROOT,"baseunitb","q1")
    tests = {a["name"]:{tuple(t["args"][0]):t["expected"] for t in a["tests"]} for a in o["api"]}
    alphabet = sorted({x for xs in tests[BADGE] for x in xs})
    results = {}
    for block,data in decode(read(ROOT/"scope.json")).items():
        witness = data["witness"]
        xs = tuple(witness["original"])
        lap,badge = tests[LAP][xs],tests[BADGE][xs]
        require(len({x%10 for x in xs})==1 and len(xs)<20 and badge==witness["expected"],"precondition")
        pairs = [(list(xs[:i]) + [x] + list(xs[i:]),lap[:i]+[0]+lap[i:]) for i in range(1,len(xs))
                 for x in alphabet if x%10!=xs[0]%10]
        chosen, = [j for j,(s,_) in enumerate(pairs) if s==witness["modified"]]
        require(len(pairs)==witness["compared"],"source probes")
        rows = {}
        for case,variant in data["variants"].items():
            if variant["public"]!=list(range(1,9)):
                continue
            actual = sample(variant["text"],[s for s,_ in pairs])
            require(actual[chosen]==variant["witness"][-1],"counterexample drift")
            ok = [a=={LAP:wanted,BADGE:badge} for a,(_,wanted) in zip(actual,pairs,strict=True)]
            rows[case] = dict(first=ok[chosen],preserved=sum(ok),tested=len(pairs))
        results[block] = rows
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(encode(compare()))
