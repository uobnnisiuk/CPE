"""Isolated supported diagnosis. Stop projecting at the first contradictory public pair."""
import ast
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.generative.formula import contained
from cpe.plant import encode,decode,read,save_new,require,version
from cpe.studio import bridge,composition,instruments,links,workshop
from cpe.studio.work import content
from cross_e108 import trial
from cross_invariance220 import ROOT,contrast
from study_clock220 import clock,extended
from study_outcome import receipts
from study_relations205 import material
from study_salvage204 import screen


def evidence(job,d,block):
    previous = decode(read(ROOT/"short.json"))["220-test"]
    require(previous["proposal"]["output"]==job["provider"] and previous["proposal"]["key"]=="absolute"
            and previous["projection"][block]["stop"]=="contradiction between public projections","new hypothesis")
    past = {}
    for n,r in enumerate(job["examples"],1):
        for who in sorted({abs(x) for x in r["xs"]}):
            ids = [i for i,x in enumerate(r["xs"]) if abs(x)==who]
            xs = tuple(r["xs"][i] for i in ids)
            ys = [r["history"][i] for i in ids]
            i,old = past.setdefault(xs,(n,ys))
            if old!=ys:
                return dict(rejected="separate input subsequences by absolute value",
                            public_rows=[i,n],same_inputs=list(xs),different_results=[old,ys],
                            first_error=d["screen"]["errors"][0])
    raise ValueError("missing contradiction")


def question(o,d,name,example):
    message = ("The order and implementation are data. Keep one common input sequence. Try filling "
        "a single gap immediately AFTER the report inside the existing loop. The equipment will "
        "apply one integer expression independently to every element of the persistent state vector. "
        "tick is the current integer element. Supply only the expression on tick, min, max and "
        "integer literals. To decline use tick. No assignment, list or commentary.\n"+
        instruments.compact(o)+"\n"+d["units"][name]+"\nEvidence: "+instruments.compact(example))
    return dict(format="json",schema=links.format_object(dict(expression=dict(type="string"))),
                text=message.replace("<|","< |"))


def repair(o,d,job,expr):
    if not contained(expr) or len(expr)>160:
        return dict(stop="no expression")
    try:
        t = ast.parse(expr,mode="eval")
    except (SyntaxError,ValueError,RecursionError):
        return dict(stop="syntax")
    if any(isinstance(n,ast.Name) and n.id not in ("tick","max","min") for n in ast.walk(t)):
        return dict(stop="name")
    name,target = job["provider"],job["target"]
    body = dict(clock(d["units"][name],expr))["after"]
    text = content(workshop.combine(d,name,body),o)
    parent = screen(o,text,1)
    passed = parent["trace"]["passed"]
    report = dict(text=text,public=passed)
    if not parent["units"] or not set(passed)>set(d["trace"]["passed"]):
        return report
    if any(t["name"]==name and t["result"]!="passed" for t in parent["trace"]["conditions"]):
        return report
    option, = extended(job)
    code = composition.render(job,option)
    combined = content(workshop.combine(parent,target,code),o)
    report["combined"] = dict(text=combined,public=screen(o,combined,2)["trace"]["passed"])
    return report


def collect(folder,archive=None):
    result = {}
    for block in "ab":
        o,ds = material(220,"q1",block,None)
        d = ds[2]
        job = bridge.aligned(o,*[a["name"] for a in o["api"]])
        require(ds[0]["trace"]["passed"]==ds[1]["trace"]["passed"]==d["trace"]["passed"],"different stall")
        seed = receipts(ROOT,"baseunit"+block,"q1")[2][3]["seed"]
        proof = evidence(job,d,block)
        for i in ([0,1] if block=="a" else [1,0]):
            name = block+("-observed" if i else "-without")
            msg = question(o,d,job["provider"],proof if i else "withheld")
            path = folder/name
            old = archive[name] if archive else decode(read(path)) if path.exists() else None
            t = cpu()
            call = trial(encode(o),name,(msg,seed),old and old["call"],arm="baseunit",
                         maximum=240,assemble=lambda _: "")
            elapsed = old["cpu_ns"] if old else cpu()-t
            raw, = [e["details"]["response"]["text"] for e in call["events"] if e["event"]=="Inference"]
            expr = (links.read_reply(raw,["expression"]) or {}).get("expression")
            trials = {block+str(r["number"]):dict(changes=dict(after=repair(o,r,job,expr))) for r in ds[1:3]}
            check = contrast(trials)["blocks"][block]
            row = dict(call=call,cpu_ns=elapsed,expression=expr,trials=trials,check=check)
            if not old:
                save_new(path,encode(row))
                print(name,seed,call["input"],call["output"],flush=True)
            result[name] = row
    require(not archive or result==archive,"replay diverged")
    return result


def assess(rows,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    o,_ = material(220,"q1","a",None)
    exam = decode(snapshot(private/"e220"/"exam",decode(read(ROOT/"results.json"))["criteria"])["q1.exam.json"])
    scores = {}
    for key,r in rows.items():
        for index,item in r["trials"].items():
            p = item["changes"]["after"]
            for stage,variant in (("edited",p),("combined",p.get("combined",{}))):
                if "text" in variant:
                    ids = outcomes(o,variant["text"],exam)
                    scores[key+"-"+index+"-"+stage] = dict(version=version(variant["text"]),
                                                          hits=len(ids) if ids is not None else None)
    return scores


if __name__=="__main__":
    mode,path,*args = sys.argv[1:]
    folder = Path(path)
    if mode=="run":
        folder.mkdir(exist_ok=True)
        save_new(folder/"slot.json",encode(collect(folder)))
    else:
        require(mode in ("check","assess"),"mode")
        rows = collect(folder,decode(read(folder/"slot.json")))
        sys.stdout.buffer.write(encode(rows if mode=="check" else assess(rows,Path(args[0]))))
