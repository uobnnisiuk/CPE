"""Locate public opportunities before the next job. No independent grades are read."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, construct, salvage
from study_outcome import receipts

ROOT = Path("records/e272")


def records():
    for n in range(234,272):
        root = Path("records/e"+str(n))
        if not (root/"production.json").is_file():
            continue
        arms = decode(read(root/"results.json"))["arms"]
        for m in sorted(arms):
            duty = m[:-1] in ("baseretune","baseviable")
            if not duty and m[:-1] not in ("basereclaim","basepairwork"):
                continue
            for key in sorted(arms[m]):
                yield n,key,m,duty


def scan():
    panel = {}
    for n,k,m,duty in records():
        root = Path("records/e"+str(n))
        o,book,calls = receipts(root,m,k)
        trials = book["attempts"] if book else []
        head = trials[0] if trials else None
        group = "duties" if duty else "other"
        info = dict(group=group,route=head and head["plan"]["route"],
                    refused=bool(head and not head["units"]),recovery=None)
        for i,d in enumerate(trials):
            if d["plan"]["route"]!="reclaim":
                continue
            require(i and not info["recovery"],"unexpected recovery")
            task = construct.frontier(o,d) if salvage.observed(d) else None
            prior = trials[d["base"]-1]
            j = d["calls"]
            c = calls[j] if j<len(calls) else None
            full = branching.instructions(o)
            full["text"] = branching.stable_request(o,m[4:-1],full["text"])
            whole = bool(c and c["node"]=="retry" and c["maximum"]==1600 and c["message"]==full)
            reason = ("unobserved" if not salvage.observed(d) else
                      "adopted" if d["selected"]==i+1 else
                      "no unaffected peer" if not task or not task[2] else
                      "no next slot" if c is None else
                      "other activity" if not whole else "whole")
            info["recovery"] = dict(reason=reason,prior=prior["number"],at=j,
                candidate=d["candidate"],public=d["trace"]["passed"],selected=d["selected"],
                name=task[0] if task else None,preserve=task[2] if task else [],
                next_seed=c and c["seed"],next_request=c and version(c["message"]))
        panel[f"{n}-{k}-{m}"] = info
    return panel


if __name__=="__main__":
    sys.stdout.buffer.write(encode(scan()))
