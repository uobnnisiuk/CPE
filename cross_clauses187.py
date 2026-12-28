"""Paired last-call diagnostic on sealed E186 fresh runs with multiple matches."""
from itertools import product
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import clauses, finite, workshop
from cross_e108 import trial
from study_outcome import receipts
from study_workshop import Lineage, ordered
from studio_evidence import snapshot

ROOT = Path("records/e186")


def starts():
    for arm in ("basefresha","basefreshb"):
        for key in ("m1","m2","m3","m4"):
            order,data,calls = receipts(ROOT,arm,key)
            nodes = list(ordered(Lineage(**data["trial_graph"])))
            if not any(n["kind"]=="reuse-result" and
                       n["value"]["result"].get("value",{}).get("matched",0)>1 for n in nodes):
                continue
            grid, = [n["value"]["grid"] for n in nodes if n["kind"]=="search-input"]
            files, = [n["value"]["files"] for n in nodes if n["kind"]=="use-test"]
            require(len(calls)==5 and calls[-1]["node"]=="build-rows"
                    and calls[-1]["maximum"]==clauses.LIMIT,"pair mismatch")
            yield key+"-"+arm[-1],order,calls[-1]["seed"],files,grid


def run(folder,saved=None):
    rows = {}
    for name,order,seed,files,grid in starts():
        path = folder/name
        record = saved[name] if saved is not None else decode(read(path)) if path.exists() else None
        msg = clauses.request(order,workshop.experiment_prompt)
        def project(cell,response):
            source = clauses.combine(order,msg["start"]+response,files["probe.py"])
            if not source:
                return ""
            result = cell.tool("L1",finite.DEVICE.spec,source,grid)
            first = result["value"]["first"] if result["ok"] else None
            return encode(dict(zip(order["fields"],first,strict=True))).decode() if first else ""
        if saved is not None or path.exists():
            require(type(record) is dict,"missing trial")
        row = trial(encode(order),name,(msg,seed),record,maximum=clauses.LIMIT,arm="basetrans",
                    projection=project,record_unusable=True)
        if record is None:
            save_new(path,encode(row))
            print(name,row["output"],flush=True)
        else:
            require(encode(record)==encode(row),"changed replay")
        rows[name] = row
    require(len(rows)==3,"different opportunities")
    return rows


def compare(order,source,files,grid,accepted):
    # Probe the additional and combined tests on the same public inputs.
    from study_space186 import metrics
    from cpe.studio import lab_worker
    points = list(map(list,product(*grid)))
    require(len(points)<=4096,"diagnostic bound")
    result = {}
    for kind,program in (("additional",clauses.combine(order,source)),
                         ("both",clauses.combine(order,source,files["probe.py"]))):
        scores = None
        if program:
            sweep = finite.sweep(program,grid)
            if sweep["ok"]:
                scores = []
                for i in range(0,len(points),60):
                    caller = ("def batch(xs):\n    return [all(probe(p).values()) for p in "
                              +repr(points[i:i+60])+"]\n")
                    obs = lab_worker.run({"probe.py":program,"batch.py":caller},"batch",[],trace=False)
                    require(obs["ok"] and len(obs["value"])==len(points[i:i+60]),"batch")
                    scores.extend(obs["value"])
                require(sum(scores)==sweep["value"]["matched"] and
                        next((p for p,f in zip(points,scores,strict=True) if f),None)==
                        sweep["value"]["first"],"diagnostic drift")
        result[kind] = metrics(points,scores,accepted)
    return result


def assess(rows,exam):
    tests = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    result = {}
    for name,order,_,files,grid in starts():
        call, = [e["details"] for e in rows[name]["events"] if e["event"]=="Inference"]
        source = call["message"]["start"]+call["response"]["text"]
        accepted = decode(tests[name.split("-")[0]+".exam.json"])
        values = {tuple(row[k] for k in order["fields"]) for row in accepted}
        result[name] = compare(order,source,files,grid,values)
    return result


if __name__=="__main__":
    cmd,location,*args = sys.argv[1:]
    path = Path(location)
    if cmd=="run":
        path.mkdir(parents=True,exist_ok=True)
        save_new(path/"pilot.json",encode(run(path)))
    else:
        rows = run(path.parent,decode(read(path)))
        sys.stdout.buffer.write(encode(assess(rows,Path(args[0])) if cmd=="assess" else rows))
