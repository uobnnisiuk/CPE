"""Diagnostic only. Evaluate source-derived instruments on frozen public proposals."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import candidates, ground, workshop
from cross_e108 import trial
from study_outcome import receipts
from study_workshop import Lineage, ordered

CASES = [("e180","h2","baseplaina"), ("e179","g3","basefreeb"),
         ("e179","g3","basefreea"), ("e179","g2","basefreeb")]


def patterns(key):
    for era,task,arm in CASES:
        if task==key:
            order,data,_ = receipts(Path("records")/era,arm,key)
            result, = [n["value"]["result"] for n in ordered(Lineage(**data["trial_graph"]))
                       if n["kind"]=="formulation"]
            rows = candidates.choices(order,data["first"],result)
            require(len(rows)==3,"missing alternative")
            yield arm,order,rows


def inputs(key):
    return {tuple(row[k] for k in order["fields"]):row for _,order,rows in patterns(key)
            for row in rows.values()}


def plans():
    for key in ("h2","g3","g2"):
        _,order,_ = next(patterns(key))
        for seed in (74,86):
            for style in ("work","trait"):
                msg = candidates.request(order,workshop.experiment_prompt,style=="trait")
                yield f"{key}-{seed}-{style}",key,order,msg,seed


def run(folder,saved=None):
    results = {}
    for name,key,order,msg,seed in plans():
        path = folder/name
        old = saved[name] if saved is not None else decode(read(path)) if path.exists() else None
        if saved is not None or path.exists():
            require(type(old) is dict,"missing trial")

        def project(cell,response):
            files = {"probe.py":msg["start"]+response}
            observed = {xs:ground.checks(cell.tool("L1",workshop.DEVICE.spec,
                                                   files,"probe",list(xs))) for xs in inputs(key)}
            _,_,rows = next(patterns(key))
            checks = {label:observed[tuple(row[k] for k in order["fields"])]
                      for label,row in rows.items()}
            selected = candidates.decide(checks)
            return encode(rows[selected]).decode() if selected in rows else ""

        row = trial(encode(order),name,(msg,seed),old,arm="basetrans",maximum=1200,
                    projection=project)
        if old is None:
            save_new(path,encode(row))
            print(name,row["output"],flush=True)
        else:
            require(encode(old)==encode(row),"different trial")
        results[name] = row
    return results


if __name__=="__main__":
    cmd,target,*args = sys.argv[1:]
    path = Path(target)
    if cmd=="run":
        path.mkdir(mode=0o700,parents=True,exist_ok=True)
        save_new(path/"cases.json",encode(run(path)))
    else:
        raw = read(path)
        rows = run(path.parent,decode(raw))
        require(encode(rows)==raw,"different diagnostic")
        if cmd=="check":
            sys.stdout.buffer.write(raw)
        elif cmd=="assess":
            sys.stdout.buffer.write(encode(assess(rows,Path(args[0]))))
        else:
            raise ValueError(cmd)
