"""At the same public handoff as E211, select among composed candidates or abstain."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import composition, links, workshop
from cpe.studio.work import content
from cross_capacity211 import origin, trial


def collect(root,archive=None):
    order,d,job,calls,_,pos = origin(210)
    c = calls[pos]
    task,plan,msg = composition.plan(order,d,job["target"],c["message"])
    require(task==job and plan["action"]=="select","unchanged opportunity")
    rows = dict(plan=plan)
    for size in ("large","base"):
        path = root/size
        stored = archive[size] if archive is not None else decode(read(path)) if path.exists() else None
        def render(reply):
            choice = (links.read_reply(reply,["choice"]) or {}).get("choice")
            edit = plan["choices"].get(choice)
            if not edit:
                return d["text"]
            body = composition.render(job,edit)
            return content(workshop.combine(d,job["target"],body),order)
        start = cpu()
        row = trial(encode(order),size,(msg,c["seed"]),stored and stored["call"],
                    maximum=120,assemble=render,arm=size+"unit")
        elapsed = stored["cpu_ns"] if stored else cpu()-start
        require(type(elapsed) is int and elapsed>0,"CPU")
        rows[size] = dict(cpu_ns=elapsed,call=row)
        if not stored:
            save_new(path,encode(rows[size]))
            print(size,row["input"],row["output"],flush=True)
    require(archive is None or rows==archive,"selection drift")
    return rows


def assess(results,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    order,d,job,*_ = origin(210)
    bank = snapshot(private/"e210/exam",decode(read(Path("records/e210/results.json")))["criteria"])
    cases = decode(bank["q1.exam.json"])
    products = {m:results[m]["call"]["product"] for m in ("large","base")}
    for k,edit in results["plan"]["choices"].items():
        body = composition.render(job,edit)
        products[k] = content(workshop.combine(d,job["target"],body),order)
    row = {}
    for k,text in products.items():
        hits = outcomes(order,text,cases)
        row[k] = dict(sha=version(text),accepted=None if hits is None else len(hits))
    return row


if __name__=="__main__":
    mode,file,*args = sys.argv[1:]
    path = Path(file)
    if mode=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"sessions.json",encode(collect(path)))
    else:
        require(mode in ("check","assess"),"mode")
        data = collect(path.parent,decode(read(path)))
        if mode=="assess":
            data = assess(data,Path(args[0]))
        sys.stdout.buffer.write(encode(data))
