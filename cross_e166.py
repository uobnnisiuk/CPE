"""Ablate observed rows at the E166 restart. Post-seal only, no new dispatch."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, save_new
from cpe.studio import branching, construct, instruments as io
from cross_e108 import trial
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts

ROOT = Path("records/e166")


def context():
    order,data,calls = receipts(ROOT,"testinput","p1")
    base,changed,restart = data["attempts"][5:8]
    target = calls[10]
    plain = branching.instructions(order)
    require(changed["base"]==6 and changed["selected"]==restart["base"]==7
            and restart["calls"]==11 and target["node"]=="retry" and target["seed"]==81
            and target["message"]==plain and target["maximum"]==1600,"unmatched intervention")
    full = construct.comparison_prompt(changed,base,changed)
    prefix,info,tail = full.split("\n",3)[1:]
    body = decode(info.encode())
    require(body.pop("examples") and "Last change" in tail and "Active code" in tail,
            "missing treatment")
    masked = "\n"+prefix+"\n"+io.compact(body)+"\n"+tail
    return order,restart["text"],{name:dict(plain,text=(plain["text"]+extra).replace("<|","< |"))
                                 for name,extra in (("plain",""),("full",full),("masked",masked))}


def sample(name,record=None):
    order,_,plans = context()
    return trial(encode(order),name,(plans[name],81),record,
                 record_unusable=True,maximum=1600)


def report(records,exam=None):
    order,prior,plans = context()
    results = decode(read(ROOT/"results.json"))
    require(digest(read(ROOT/"testinput.zip"))==results["archives"]["testinput"]
            and records.keys()==plans.keys(),"changed archive")
    require(all(sample(key,records[key])==records[key] for key in plans),"replay")
    result = dict(rows=records,reproduced=records["plain"]["product"]==prior,
                  passed={k:branching.trace(order,v["public"])["passed"] if v["product"] else []
                          for k,v in records.items()})
    if exam:
        tests = decode(snapshot(exam,results["criteria"])["p1.exam.json"])
        from study_movement153 import outcomes
        result["technical"] = {k:evaluate(order,v["product"],tests) for k,v in records.items()}
        _,material,_ = receipts(ROOT,"testinput","p1")
        base = outcomes(order,material["attempts"][6]["text"],tests)
        result["independent"] = {}
        for k,v in records.items():
            after = outcomes(order,v["product"],tests)
            result["independent"][k] = (dict(before=len(base),after=len(after),
                gained=len(after-base),lost=len(base-after),total=sum(map(len,tests.values())))
                if after is not None and base is not None else None)
    return result


if __name__=="__main__":
    cmd,path,*args = sys.argv[1:]
    path = Path(path)
    if cmd=="generate":
        require(not args and path.name in context()[2] and not path.exists(),"new run only")
        save_new(path,encode(sample(path.name)))
    elif cmd=="grade":
        records = {k:decode(read(path/k)) for k in context()[2]}
        save_new(Path(args[1]),encode(report(records,Path(args[0]))))
    else:
        require(cmd=="check","command")
        data = decode(read(path))
        expected = report(data["rows"],Path(args[0]) if args else None)
        require(all(data[k]==v for k,v in expected.items()),"assessment drift")
        sys.stdout.buffer.write(encode(data))
