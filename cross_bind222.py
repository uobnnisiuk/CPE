"""Known transfer opportunity only. No private input until all four outputs seal."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, bridge, composition, experience, instruments
from cpe.studio.work import content
from cross_e108 import trial

ROOT = Path("records/e222")


def task(order,record):
    good,bad = [],[]
    for i,a in enumerate(order["api"]):
        r = record["models"][a["name"]]["base"+str(record["seed"]+1+i)+"B"]
        require(r["order"]==version(order),"order changed")
        mismatch = [(t,c["outcome"]) for t,c in zip(a["tests"],r["checks"],strict=True)
                    if not c["match"]]
        if not mismatch:
            good.append((a["name"],r["spec"]))
        else:
            test,out = min(mismatch,key=lambda p:len(p[0]["args"][0]))
            require(out["ok"],"not a contradiction")
            bad.append((a["name"],r["spec"],dict(input=test["args"][0],
                       required=test["expected"],model_returned=out["value"])))
    (provider,source), = good
    (name,failed,witness), = bad
    job = bridge.aligned(order,provider,name)
    require(job and composition.matches(job,cross_check=True)==[],"review automatic route")
    return provider,source,name,failed,witness


def collect(folder,archive=None):
    raw = read(Path("examples/e222/q1.json"))
    o = decode(raw)
    provider,source,name,failed,witness = task(o,decode(read(ROOT/"early.json")))
    result = {}
    for bound,feedback in ((False,False),(True,True),(True,False),(False,True)):
        label = ("bind" if bound else "open")+("-feedback" if feedback else "-only")
        msg = branching.instructions(o,plan=dict(route="local",target=name))
        msg["text"] += ("\nData: this other function passed its public examples, not a proof.\n"+source)
        head = "def "+name+"(xs):\n"
        if feedback:
            msg["text"] += ("\nA separate proposed reference failed this public case. "
                "Reject it as a general oracle. Identify the invalid assumption, rederive "
                "the rule and implement the corrected function. Data only, do not hard-code.\n"+
                instruments.compact(witness)+"\nFailed reference (excerpt):\n"+failed[:1800])
        if bound:
            head += "    shared_value = "+provider+"(xs)\n"
            msg["text"] += ("\nThe first assignment already obtains "+provider+
                            "(xs) as shared_value. Use this value directly.")
        msg["text"] += "\nComplete only the remaining indented body. Do not repeat the header."
        msg["text"] = msg["text"].replace("<|","< |")
        msg["start"] = head
        msg = experience.advise(experience.verification(o),msg)
        def assemble(response):
            return content(source+"\n"+head+response,o)
        path = folder/label
        old = None
        if archive is not None or path.exists():
            old = archive[label] if archive is not None else decode(read(path))
            require(type(old) is dict and type(old.get("call")) is dict,"recording")
        t = cpu()
        call = trial(raw,label,(msg,74),old["call"] if old is not None else None,arm="baseunit",
                     maximum=1600,record_unusable=True,assemble=assemble)
        row = dict(call=call,cpu_ns=old["cpu_ns"] if old is not None else cpu()-t,
                   source=version(source),target=name,feedback=feedback,bound=bound,
                   public=branching.trace(o,call["public"])["passed"])
        result[label] = row
        if old is None:
            save_new(path,encode(row))
            print(label,row["public"],call["output"],call["wall_ns"],flush=True)
    require(archive is None or encode(archive)==encode(result),"changed binding")
    return result


if __name__=="__main__":
    mode,destination,*extra = sys.argv[1:]
    path = Path(destination)
    if mode=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"bind.json",encode(collect(path)))
    else:
        archive = decode(read(path))
        require(mode in ("check","assess") and type(archive) is dict,"mode")
        result = collect(path.parent,archive)
        if mode=="assess":
            from studio_evidence import snapshot
            from study_movement153 import outcomes
            order = decode(read(Path("examples/e222/q1.json")))
            cases = decode(snapshot(Path(extra[0]),decode(read(ROOT/"results.json"))["criteria"])["q1.exam.json"])
            scores = {}
            for k,r in result.items():
                source = r["call"]["product"]
                hits = outcomes(order,source,cases) if source else None
                scores[k] = dict(product=version(source),independent=None if hits is None else len(hits))
            result = scores
        sys.stdout.buffer.write(encode(result))
