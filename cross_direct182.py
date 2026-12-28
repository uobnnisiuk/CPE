"""Paired diagnosis on independent drafts. Never substitute a new product in production."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import candidates, design, lab_worker, workshop
from cross_e108 import trial
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts

ROOT = Path("records/e182")


def groups():
    # The direct baseline is verified by cross_retry179 with --e182.
    trials = decode(read(ROOT/"retry.json"))
    for mode in ("baseplaina","baseplainb"):
        for key in ("j1","j2","j3","j4"):
            order,data,calls = receipts(ROOT,mode,key)
            seed = calls[0]["seed"]
            first = data["first"]
            texts = [first]+[trials[key+"-"+str(i)]["product"] for i in range(seed+1,seed+4)]
            rows = {}
            for i,text in enumerate(texts):
                row = design.read_design(order,text)
                if row and row not in rows.values():
                    rows["current" if i==0 else "direct"+str(i+1)] = row
            yield key+"-"+str(seed),order,rows,seed+4


def run(folder, saved=None):
    output = {}
    for name,order,rows,seed in groups():
        if len(rows)<2:
            continue
        path = folder/name
        old = saved[name] if saved is not None else decode(read(path)) if path.exists() else None
        if saved is not None or path.exists():
            require(type(old) is dict,"missing trial")
        msg = candidates.compact(order,workshop.experiment_prompt)

        def resolve(cell,response):
            files = {"probe.py":msg["start"]+response}
            checked = {}
            for k,row in rows.items():
                xs = [row[f] for f in order["fields"]]
                if not lab_worker.valid(files,"probe",xs):
                    checked[k] = None
                    continue
                raw = cell.tool("L1",workshop.DEVICE.spec,files,"probe",xs)
                checked[k] = candidates.boolean(raw)
            selected = candidates.decide(checked)
            return encode(rows[selected]).decode() if selected in rows else ""

        sample = trial(encode(order),name,(msg,seed),old,arm="basetrans",
                       maximum=1200,projection=resolve)
        if old is None:
            save_new(path,encode(sample))
            print(name,sample["output"],flush=True)
        else:
            require(encode(sample)==encode(old),"diagnostic drift")
        output[name] = sample
    return output


def assess(records,exam):
    tests = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    report = {}
    for name,order,rows,seed in groups():
        accepted = decode(tests[name.partition("-")[0]+".exam.json"])
        def passed(text):
            verdict = evaluate(order,text,accepted)["verdict"]
            require(verdict in ("Pass","Fail"),"missing acceptance")
            return verdict=="Pass"

        valid = {label:passed(encode(row).decode()) for label,row in rows.items()}
        record = dict(distinct=len(rows),valid=valid,tested=name in records)
        if name in records:
            data = records[name]
            text = data["product"]
            chosen = next((k for k,row in rows.items() if encode(row).decode()==text),None)
            msg = candidates.compact(order,workshop.experiment_prompt)
            response, = [e["details"]["response"] for e in data["events"] if e["event"]=="Inference"]
            files = {"probe.py":msg["start"]+response["text"]}
            tools = iter(e["details"]["result"] for e in data["events"] if e["event"]=="Tool")
            checks = {}
            for k,r in rows.items():
                xs = [r[f] for f in order["fields"]]
                checks[k] = candidates.boolean(next(tools)) if lab_worker.valid(files,"probe",xs) else None
            decision = candidates.decide(checks)
            require(next(tools,None) is None and chosen==(decision if decision in rows else None),
                    "projection not supported")
            record.update(decision=decision,observed={k:v and v["feasible"] for k,v in checks.items()},
                          selected=chosen,selected_valid=passed(text) if chosen else None,
                          seed=seed)
        report[name] = record
    return report


if __name__=="__main__":
    cmd,target,*args = sys.argv[1:]
    path = Path(target)
    if cmd=="run":
        path.mkdir(mode=0o700,parents=True,exist_ok=True)
        save_new(path/"direct.json",encode(run(path)))
    else:
        raw = read(path)
        rows = run(path.parent,decode(raw))
        require(encode(rows)==raw,"different comparison")
        if cmd=="check":
            sys.stdout.buffer.write(raw)
        elif cmd=="assess":
            sys.stdout.buffer.write(encode(assess(rows,Path(args[0]))))
        else:
            raise ValueError(cmd)
