"""E246 known-order commissioning, no private evidence in any treatment."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, shape
from cross_e108 import trial
from cross_input245 import ROOT, assess, receipts


def run(folder,old=None):
    out = {}
    controls = decode(read(ROOT/"follow.json"))
    for suffix in "ab":
        order,book,calls = receipts(ROOT,"basereclaim"+suffix,"q1")
        draft = book["attempts"][0]
        evidence = shape.handoff(order,draft)
        whole = branching.instructions(order,draft)
        call = calls[1]
        matched = controls["whole-"+suffix]
        require(evidence and version(whole)==matched["commission"]
                and version(draft["text"])==matched["base"]
                and call["seed"]==matched["record"]["seed"] and call["maximum"]==1600,
                "different opportunities")
        whole["text"] += ("\nCheck what the code assumes about its inputs and what the order supplies. "
                          "Find a shared cause if any. Preserve computations that already work.")
        variants = ("question","full","focus")
        for mode in variants if suffix=="a" else reversed(variants):
            key = mode+"-"+suffix
            path = folder/key
            msg = whole if mode=="question" else shape.prepare(order,draft,evidence,full=mode=="full")
            prior = old[key] if old is not None else decode(read(path)) if path.exists() else None
            if old is not None or path.exists():
                require(isinstance(prior,dict) and isinstance(prior.get("record"),dict)
                        and prior["record"].get("events"),"missing trial")
            def assemble(raw):
                return shape.attach(order,draft,raw)
            start = cpu()
            row = trial(encode(order),key,(msg,call["seed"]),prior and prior["record"],
                        record_unusable=True,maximum=call["maximum"],
                        assemble=None if mode=="question" else assemble,arm="baseunit")
            entry = dict(record=row,commission=version(msg),base=version(draft["text"]),
                         evidence=evidence if mode!="question" else None,
                         cpu_ns=prior["cpu_ns"] if prior else cpu()-start)
            out[key] = entry
            if prior is None:
                save_new(path,encode(entry))
                print(key,flush=True)
    require(old is None or encode(out)==encode(old),"changed trial")
    return out


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    folder = Path(path)
    if action=="run":
        folder.mkdir(exist_ok=True)
        save_new(folder/"known.json",encode(run(folder)))
    else:
        data = decode(read(folder))
        require(action in ("check","assess") and isinstance(data,dict),"no recording")
        checked = run(folder.parent,data)
        sys.stdout.buffer.write(encode(checked if action=="check" else assess(checked,Path(args[0]))))
