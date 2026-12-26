"""Post-seal comparison of the first decision and downstream effects."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, read, require, version
from cpe.studio.purpose import contract
from study_purpose import journey
from study_workshop import report as workshop


def assess(key, mode, archive, record):
    calls = [r["details"] for r in map(decode,archive.read(key+"/runs/job/events.jsonl").splitlines())
             if r["event"]=="Inference"]
    first = next((i for i,call in enumerate(calls) if call["node"]=="distance"),len(calls))
    prefix = [{k:v for k,v in call.items() if k!="elapsed_ns"} for call in calls[:first]]
    trace = journey(archive,key,record["grades"],None,None)
    test = None
    if first<len(calls):
        call = calls[first]
        message = call["message"]
        choices = message["schema"]["properties"]["action"]["enum"]
        suffix = contract(choices)
        explicit = message["text"].endswith(suffix)
        require(explicit==(mode=="respond"),"unexpected decision context")
        body = dict(message,text=message["text"].removesuffix(suffix))
        test = dict(before=version(prefix),original=version(body),seed=call["seed"],cap=call["maximum"])
    trace["predecision"]=test
    return trace


def report():
    root=Path("records/e131")
    batch=workshop("e131")
    require(encode(batch)==read(root/"workshop.json"),"unbound workshop summary")
    results=decode(read(root/"results.json"))
    rows,totals={},{}
    for mode in ("purpose","respond"):
        counts=Counter()
        with ZipFile(root/(mode+".zip")) as archive:
            for key,item in batch["orders"].items():
                run=item["arms"][mode]
                t=assess(key,mode,archive,results["arms"][mode][key])
                rows.setdefault(key,{})[mode]=dict(**t,run=run)
                counts.update({k:run[k] for k in
                    ("calls","tools","total_tokens","elapsed_ns","interventions","versions")})
                counts.update(delivered=int(run["shipped"]),ever=int(bool(run["qualified"])))
                for e in t["assessments"]:
                    counts[e["state"]+("_passed" if e["passed_after_seal"] else "_failed")]+=1
                    counts["assessments"]+=1
        totals[mode]=counts
    matched, added, lost, regressions = [],[],[],[]
    for key,item in batch["orders"].items():
        a,b=(rows[key][m] for m in ("purpose","respond"))
        common=item["same_first"] and a["predecision"] and a["predecision"]==b["predecision"]
        if common:
            matched.append(key)
        ctrl,other=a["run"],b["run"]
        if common and not ctrl["shipped"] and not other["initial"] and other["shipped"]:
            added.append(key)
        if ctrl["shipped"] and not other["shipped"]:
            lost.append(key)
        if other["initial"] and not other["shipped"]:
            regressions.append(key)
    return dict(orders=rows,summary=totals,matched=matched,added=added,lost=lost,regressed=regressions)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
