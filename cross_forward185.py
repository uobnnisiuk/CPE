"""Replay the four E184 checks with one source-only derivation in the final slot."""
from math import prod
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import candidates, forward, workshop
from cross_e108 import trial
from study_outcome import receipts
from study_workshop import Lineage, ordered
from studio_evidence import snapshot

ROOT = Path("records/e184")


def plans():
    for key in ("l1","l2"):
        for arm in ("basereusea","basereuseb"):
            order,data,calls = receipts(ROOT,arm,key)
            nodes = list(ordered(Lineage(**data["trial_graph"])))
            files, = [n["value"]["files"] for n in nodes if n["kind"]=="use-test"]
            grid, = [n["value"]["grid"] for n in nodes if n["kind"]=="search-input"
                     and n["value"]["method"]=="domains"]
            require(len(calls)==5 and calls[-1]["node"]=="domains","different start")
            yield key+"-"+arm[-1],key,order,calls[-1]["seed"],files,grid


def run(folder,saved=None):
    out = {}
    for name,key,order,seed,files,grid in plans():
        path = folder/name
        old = saved[name] if saved is not None else decode(read(path)) if path.exists() else None
        request = forward.request(order,workshop.experiment_prompt)
        def project(cell,response):
            def measure(files,entry):
                return cell.tool("L1",workshop.DEVICE.spec,files,entry,[]),entry
            report,_ = forward.measure(order,request["start"]+response,files,measure)
            xs = forward.pick(report)
            if xs:
                obs = cell.tool("L1",workshop.DEVICE.spec,files,"probe",xs)
                if candidates.boolean(obs)=={"feasible":True}:
                    return encode(dict(zip(order["fields"],xs,strict=True))).decode()
            return ""
        if saved is not None or path.exists():
            require(type(old) is dict,"missing")
        row = trial(encode(order),name,(request,seed),old,arm="basetrans",
                    maximum=forward.LIMIT,projection=project,record_unusable=True)
        if old is None:
            save_new(path,encode(row))
            print(name,row["output"],flush=True)
        else:
            require(encode(row)==encode(old),"changed receipt")
        out[name] = row
    return out


def assess(rows,exam):
    tests = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    out = {}
    for name,key,order,_,files,grid in plans():
        receipt = rows[name]
        events = [e["details"]["result"] for e in receipt["events"] if e["event"]=="Tool"]
        points = forward.proposals(order,events[0])
        flags = forward.verdicts(events[1],points) if len(events)>1 else None
        accepted = decode(tests[key+".exam.json"])
        valid = [dict(zip(order["fields"],xs,strict=True)) in accepted for xs in points or []]
        selected = [v for v,f in zip(valid,flags or []) if f]
        out[name] = dict(grid_size=prod(map(len,grid)),proposals=points,
                      valid=valid,flags=flags,inside=[all(x in a for x,a in zip(xs,grid,strict=True))
                      for xs in points or []],reverse=selected[-1] if selected else None,
                      success=decode(receipt["product"].encode()) in accepted if receipt["product"] else None)
    return out


if __name__=="__main__":
    mode,location,*args = sys.argv[1:]
    path = Path(location)
    if mode=="run":
        path.mkdir(parents=True,exist_ok=True)
        save_new(path/"trial.json",encode(run(path)))
    else:
        rows = run(path.parent,decode(read(path)))
        sys.stdout.buffer.write(encode(assess(rows,Path(args[0])) if mode=="assess" else rows))
