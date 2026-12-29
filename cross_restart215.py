"""Repeat an old order with fresh seeds, sharing only identical requests."""
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import instruments, workshop
from cpe.studio.runtime import allocation
from cross_capacity211 import trial
from cross_follow213 import ROOT, ARM
from study_outcome import receipts


def collect(root,archive=None):
    order,_,reference = receipts(ROOT,ARM,"q1")
    calls,runs = {},{}

    def run(seed,style):
        sequence = []
        meter = Counter()
        limits = allocation("base"+style+"a")
        cell = SimpleNamespace(style=style,mode="isolateunit",inference_limits=limits,totals=meter)

        def infer(node,role,msg,maximum):
            n = seed+len(sequence)
            require(role=="L1" and len(sequence)<5 and maximum<=1600,"budget")
            if not sequence:
                require(msg==reference[0]["message"] and node=="draft","changed start")
            ref = version([node,msg,maximum,n])
            if ref not in calls:
                path = root/ref
                saved = archive["calls"][ref] if archive is not None else decode(read(path)) if path.exists() else None
                start = cpu()
                c = trial(encode(order),ref,(msg,n),saved and saved["call"],
                          maximum=maximum,record_unusable=True,arm="baseunit")
                elapsed = saved["cpu_ns"] if saved else cpu()-start
                require(elapsed>0,"duration")
                calls[ref] = dict(node=node,call=c,cpu_ns=elapsed)
                if not saved:
                    save_new(path,encode(calls[ref]))
                    print(seed,style,n,node,c["input"],c["output"],flush=True)
            call = calls[ref]["call"]
            step, = [e["details"] for e in call["events"] if e["event"]=="Inference"]
            require((n,msg,maximum)==(step["seed"],step["message"],step["maximum"]),"request mismatch")
            sequence.append(ref)
            meter.update(calls=1,input_tokens=call["input"],output_tokens=call["output"])
            return step["response"]["text"]

        def exercise(text):
            meter.update(tools=1)
            return instruments.incident(order,text)

        book = workshop.run(cell,order,infer,None,exercise)
        require(meter["tools"]<limits["tools"] and meter["input_tokens"]+meter["output_tokens"]<=limits["tokens"]
                and meter["output_tokens"]<=limits["output"],"exceeded allowance")
        return dict(requests=sequence,usage=dict(meter),stop=book["stop"],
                    events=[dict(kind=n["kind"],data=n["value"]) for n in book["trial_graph"]["nodes"].values()
                            if n["kind"] in ("trimming","reduction","dependency-order","handoff","connection","automatic")],
                    trials=[dict(text=d["text"],screen=d["screen"],calls=d["calls"],plan=d["plan"],
                                 selected=d["selected"],passed=d["trace"]["passed"]) for d in book["attempts"]])

    for seed in (97,109):
        for style in ("unit","adapt","compose"):
            runs[f"{seed}-{style}"] = run(seed,style)
    data = dict(calls=calls,runs=runs)
    require(archive is None or archive==data,"repeat drift")
    return data


def assess(data,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    order,_,_ = receipts(ROOT,ARM,"q1")
    cases = decode(snapshot(private/"e213/exam",decode(read(ROOT/"results.json"))["criteria"])["q1.exam.json"])
    def grade(text):
        ids = outcomes(order,text,cases)
        if ids is not None:
            offset,result = 0,{}
            for a in order["api"]:
                name = a["name"]
                end = offset+len(cases[name])
                result[name] = sum(offset<i<=end for i in ids)
                offset = end
            return result
    return {key:[grade(t["text"]) for t in r["trials"]] for key,r in data["runs"].items()}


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
