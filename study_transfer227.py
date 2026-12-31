"""Diagnostic only. Reapply the original intervention order to the first mixed pair."""
from itertools import islice
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,version
from cpe.studio import branching, instruments, interventions, runtime, workshop
from cross_subject227 import opportunities
from study_outcome import receipts


def recover(order,book,mode):
    for choice,live,old,slot in opportunities(book):
        if choice["reason"]!="complement":
            continue
        targets = {r["id"] for r in old["trace"]["conditions"]
                   if r["name"]==choice["target"] and r["case"] in choice["other_only"]}
        # Direct and ordinary isolateunit consume one exercise per trial.
        limits = runtime.allocation(mode)
        previous = next(d for d in book["attempts"] if d["calls"]==slot-1)
        left = limits["calls"]-slot+1
        free = max(0,min(workshop.LIMIT-previous["number"]-left,
                         limits["tools"]-previous["tools"]-left-1))
        prior = set(live["trace"]["passed"])
        row = dict(active=live["number"],source=old["number"],slot=slot,spare=free,
                   target=choice["target"],attempts=[],accepted=None)
        for i,(edit,source) in enumerate(islice(interventions.interventions(
                order,live,old,targets),14),1):
            view = branching.trace(order,instruments.incident(order,source))
            passed = set(view["passed"])
            complete = bool(view["calls"]) and all(
                r["result"]!="unobserved" for r in view["conditions"])
            row["attempts"].append(dict(edit=edit,source=version(source),extra=i>free,
                                        complete=complete,passed=sorted(passed)))
            yield row,source
            if complete and passed>prior and targets & passed:
                row["accepted"] = i
                break
        yield row,None
        return
    yield None,None


def run(root,exam=None):
    rows = {}
    if exam:
        from study_movement153 import outcomes
        from studio_evidence import snapshot
        tests = decode(snapshot(exam,decode(read(root/"results.json"))["criteria"])["q1.exam.json"])
    for suffix in "ab":
        mode = "baseunit"+suffix
        order,book,_ = receipts(root,mode,"q1")
        scores = []
        if not book:
            rows[mode] = None
            continue
        for row,source in recover(order,book,mode):
            if exam and source is not None:
                hits = outcomes(order,source,tests)
                scores.append(len(hits) if hits is not None else None)
        rows[mode] = scores if exam else row
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(*map(Path,sys.argv[1:]))))
