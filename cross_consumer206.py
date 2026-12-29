"""Diagnostic after sealing. Preserve first draft and seed, alter just one repair."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, construct, instruments, workshop
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts

ROOT = Path("records/e206")


def replay(directory, saved=None):
    result = {}
    for key in ("q1","q2"):
        raw = read(Path("examples/e206")/(key+".json"))
        for block in ("a","b"):
            order,data,calls = receipts(ROOT,"baseunit"+block,key)
            tag = key+"-"+block
            require(order==decode(raw),"order drift")
            head,original = data["attempts"][:2]
            task = construct.frontier(order,head)
            samples = construct.transfers(order,task) if task else []
            providers = {s["function"] for s in samples}
            if len(providers)!=1:
                result[tag] = None
                continue
            provider, = providers
            target = task[0]
            call = calls[1]
            msg = call["message"]
            base = dict(head,units=branching.files(head["text"],head["trace"]["calls"]))
            require(msg["start"]=="def "+target+"(xs):\n" and original["plan"]["target"]==target
                    and call["maximum"]==1600 and call["node"]=="retry","repair context drift")
            def connect(start,response):
                code = response if response.lstrip().startswith(start.rstrip()) else start+response
                return content(workshop.combine(base,target,content(code,order)),order)
            require(connect(msg["start"],call["response"]["text"])==original["text"],
                    "ordinary product drift")
            note = ("\nThe installed function "+provider+" passed its own examples. "
                    "Check whether its output can be used here. Do not hardcode examples. "
                    "These are public observations on the same input.\n"+instruments.compact(samples))
            for kind in ("describe","bind"):
                prompt = dict(msg,text=msg["text"]+note)
                if kind=="bind":
                    prompt["start"] += "    shared_value = "+provider+"(xs)\n"
                    prompt["text"] += "\nThe first assignment already obtains that output as shared_value. Complete the indented body only."
                label = tag+"-"+kind
                path = directory/label
                past = saved[label] if saved is not None else decode(read(path)) if path.exists() else None
                row = trial(raw,label,(prompt,call["seed"]),past,arm="baseunit",maximum=1600,
                            record_unusable=True,assemble=lambda r:connect(prompt["start"],r))
                result[label] = row
                if past is None:
                    save_new(path,encode(row))
                    print(label,row["input"],row["output"],flush=True)
    require(saved is None or result==saved,"diagnostic drift")
    return result


def assess(saved,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    bank = snapshot(private/"e206/exam",decode(read(ROOT/"results.json"))["criteria"])
    measured = {}
    for label,d in saved.items():
        if d is None:
            continue
        key,block,kind = label.split("-")
        order,data,_ = receipts(ROOT,"baseunit"+block,key)
        target = data["attempts"][1]["plan"]["target"]
        cases = decode(bank[key+".exam.json"])
        hit = outcomes(order,d["product"],cases)
        observed = branching.trace(order,d["public"])
        measured[label] = dict(source=version(d["product"]),public=observed["passed"],
            uses=observed["calls"].get(target,{}).get("uses"),
            independent=len(hit) if hit is not None else None,total=sum(map(len,cases.values())))
    return measured


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    root = Path(path)
    if action=="run":
        root.mkdir(exist_ok=True)
        save_new(root/"sessions.json",encode(replay(root)))
    else:
        require(action in ("check","assess"),"diagnostic only")
        result = replay(root.parent,decode(read(root)))
        if action=="assess":
            result = assess(result,Path(args[0]))
        sys.stdout.buffer.write(encode(result))
