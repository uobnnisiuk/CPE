"""Post-acceptance only. Restore G1 examples in the same blind commission."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, instruments, reference, workshop
from cross_e108 import trial
from study_outcome import receipts

ROOT = Path("records/e224")


def contrast(folder, prior=None):
    results = {}
    for block in "ab":
        for kind in ("part","oracle") if block=="a" else ("oracle","part"):
            mode = "base"+kind+block
            order,material,calls = receipts(ROOT,mode,"q1")
            d = material["attempts"][0]
            call = calls[1]
            name, = [a["name"] for a in order["api"] if a["name"] in d["units"] and
                     any(x["name"]==a["name"] and x["result"]!="passed" for x in d["trace"]["conditions"])]
            direct = kind=="part"
            msg = reference.question(order,name,direct=direct)
            require(msg==call["message"] and call["maximum"]==900,"not a matched question")
            rules = dict(order,api=[dict(name=a["name"],purpose=a["purpose"]) for a in order["api"]])
            question = msg["text"].removesuffix(instruments.compact(rules))
            require(question!=msg["text"],"specification boundary")
            full = dict(msg,text=question+instruments.compact(order))
            path = folder/mode
            old = None
            if prior is not None or path.exists():
                old = prior[mode] if prior is not None else decode(read(path))
                require(type(old) is dict and type(old["call"]) is dict,"missing receipt")
            test = trial(encode(order),mode,(full,call["seed"]),old["call"] if old else None,
                         arm="baseunit",maximum=call["maximum"],
                         assemble=lambda reply: workshop.combine(d,name,msg["start"]+reply))
            row = dict(call=test,original=version(msg),target=name,
                       public=branching.trace(order,test["public"])["passed"])
            if not old:
                save_new(path,encode(row))
                print(mode,call["seed"],test["output"],len(row["public"]),flush=True)
            results[mode] = row
    require(prior is None or encode(results)==encode(prior),"changed replay")
    return results


def assess(rows,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    cases = decode(snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])["q1.exam.json"])
    order = decode(read(Path("examples/e224/q1.json")))
    result = {}
    for k,r in rows.items():
        source = r["call"]["product"]
        hits = outcomes(order,source,cases)
        result[k] = dict(product=version(source),independent=None if hits is None else len(hits))
    return result


if __name__=="__main__":
    mode,file,*args = sys.argv[1:]
    path = Path(file)
    if mode=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"examples.json",encode(contrast(path)))
    else:
        require(mode in ("check","assess"),"mode")
        prior = decode(read(path))
        require(type(prior) is dict,"missing calls")
        result = contrast(path.parent,prior)
        if mode=="assess":
            result = assess(result,Path(args[0]))
        sys.stdout.buffer.write(encode(result))
