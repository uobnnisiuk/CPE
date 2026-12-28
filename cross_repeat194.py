"""Recheck one selected known result on the same work and two other seeds."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cross_demand194 import decision, instruction, opportunities, trial


def replay(path,saved=None):
    key,order,seed,problem,source = next(t for t in opportunities() if t[0]=="m2-b")
    require(seed==88,"start drift")
    methods = ("plain","branches","dependency")
    rows = {}
    for at in (seed-12,seed+12):
        for method in methods if at<seed else reversed(methods):
            label = key+"-"+str(at)+"-"+method
            target = path/label
            old = saved[label]["call"] if saved is not None else decode(read(target)) if target.exists() else None
            require(type(old) is dict or (not target.exists() and saved is None),"missing receipt")
            msg = instruction(order,problem,source,None if method=="plain" else method)
            row = trial(encode(order),label,(msg,at),old,maximum=260,arm="baseunit",record_unusable=True)
            if old is None:
                save_new(target,encode(row))
                print(label,row["input"],row["output"],flush=True)
            rows[label] = dict(call=row,decision=decision(problem,row["product"]))
    require(saved is None or encode(rows)==encode(saved),"different replication")
    return rows


def assess(rows,private):
    from itertools import product
    from cpe.studio import counterexample
    from cross_contract188 import starts
    from studio_evidence import snapshot
    from study_composition188 import matrix
    from study_space186 import metrics
    key,era,order,_,files,grid,_,_ = next(t for t in starts() if t[0]=="m2-b")
    old = decode(read(Path("records/e188/trial.json")))[key]
    call, = [e["details"] for e in old["events"] if e["event"]=="Inference"]
    code = counterexample.program(call["message"]["start"]+call["response"]["text"],files["probe.py"],"both")
    keys = sorted(decode(old["product"].encode())["report"]["joint"]["hits"])
    points = list(map(list,product(*grid)))
    flags = matrix(code,points,keys)
    pins = decode(read(Path("records")/era/"results.json"))["criteria"]
    held = snapshot(private/era/"exam",pins)
    good = {tuple(r[k] for k in order["fields"]) for r in decode(held[key.split("-")[0]+".exam.json"])}
    def measure(need):
        return metrics(points,[all(f[k] for k in need) for f in flags],good) if need else None
    return {k:measure(v["decision"]) for k,v in rows.items()}


if __name__=="__main__":
    op,place,*extra = sys.argv[1:]
    path = Path(place)
    if op=="run":
        require(not extra,"unexpected parameter")
        path.mkdir(mode=0o700,exist_ok=True)
        save_new(path/"repeat.json",encode(replay(path)))
    elif op=="check":
        require(not extra,"unexpected parameter")
        sys.stdout.buffer.write(encode(replay(path.parent,decode(read(path)))))
    else:
        require(op=="assess" and len(extra)==1,"unknown operation")
        sys.stdout.buffer.write(encode(assess(decode(read(path)),Path(extra[0]))))
