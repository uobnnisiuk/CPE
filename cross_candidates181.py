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


def plans(compact):
    for key in ("h2","g3","g2"):
        _,order,_ = next(patterns(key))
        for seed in (74,86):
            for style in ("work","trait"):
                msg = (candidates.compact if compact else candidates.request)(order,workshop.experiment_prompt,style=="trait")
                yield f"{key}-{seed}-{style}",key,order,msg,seed


def run(folder,compact,saved=None):
    interpret = candidates.boolean if compact else ground.checks
    results = {}
    for name,key,order,msg,seed in plans(compact):
        path = folder/name
        old = saved[name] if saved is not None else decode(read(path)) if path.exists() else None
        if saved is not None or path.exists():
            require(type(old) is dict,"missing trial")

        def project(cell,response):
            files = {"probe.py":msg["start"]+response}
            observed = {xs:interpret(cell.tool("L1",workshop.DEVICE.spec,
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


def assess(saved,private,compact):
    """Only after all generators have stopped. Do not export the exam sets."""
    from exam_studio import evaluate
    from studio_evidence import snapshot
    report = {}
    for name,key,order,msg,seed in plans(compact):
        row = saved[name]
        era = next(era for era,task,_ in CASES if key==task)
        root = Path("records")/era
        bundle = snapshot(private/era/"exam",decode(read(root/"results.json"))["criteria"])
        exam = decode(bundle[key+".exam.json"])

        def passed(fields):
            verdict = evaluate(order,encode(fields).decode(),exam)["verdict"]
            require(verdict in ("Pass","Fail"),"ungraded")
            return verdict=="Pass"

        events = [e["details"]["result"] for e in row["events"] if e["event"]=="Tool"]
        checks = dict(zip(inputs(key),map(candidates.boolean if compact else ground.checks,events),strict=True))
        result = {}
        for i,(arm,original,rows) in enumerate(patterns(key)):
            require(original==order,"order changed")
            actual = {k:passed(v) for k,v in rows.items()}
            observations = {k:checks[tuple(row[f] for f in order["fields"])] for k,row in rows.items()}
            first = candidates.decide(observations)
            reverse = candidates.decide({k:observations[k] for k in ("current","alternative","model")})
            if i==0:
                require(row["product"]==(encode(rows[first]).decode() if first in rows else ""),
                        "projection drift")
            result[arm] = dict(valid=actual,
                supported={k:all(v.values()) if v else None for k,v in observations.items()},
                comparable=all(observations.values()) and len({frozenset(v) for v in observations.values()})==1,
                choice=first, reversed_choice=reverse, selected_valid=actual.get(first),
                reversed_valid=actual.get(reverse))
        report[name] = result
    return report


if __name__=="__main__":
    cmd,target,*args = sys.argv[1:]
    path = Path(target)
    compact = "--compact" in args
    if cmd=="run":
        path.mkdir(mode=0o700,parents=True,exist_ok=True)
        save_new(path/"cases.json",encode(run(path,compact)))
    else:
        raw = read(path)
        rows = run(path.parent,compact,decode(raw))
        require(encode(rows)==raw,"different diagnostic")
        if cmd=="check":
            sys.stdout.buffer.write(raw)
        elif cmd=="assess":
            sys.stdout.buffer.write(encode(assess(rows,Path(args[0]),compact)))
        else:
            raise ValueError(cmd)
