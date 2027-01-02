"""Known-order diagnostics. Select only from observations made before a commission."""
from pathlib import Path
from zipfile import ZipFile
import sys
import time

from bench_playbook import cpu
from cpe.plant import decode,digest,encode,read,require,save_new,version
from cpe.studio import runtime
from study_window268 import context
from study_outcome import receipts

ROOT = Path("records/e270")
ERAS = (251,259,261,263,265,267,269)


def opportunity(roles):
    # Infer the first eligible change from prior observations, not the later response.
    for i,event in enumerate(roles):
        slot = event["slot"]
        initial = roles[:i]
        if all(x["target"]!=event["target"] for x in initial):
            continue
        held = context(roles,slot)
        if i==2 and len(held)==2 and sum(x["complete"] for x in held.values())==1:
            return dict(slot=slot,action="assemble")
        exhausted = {x["target"] for x in initial[2:]}-held.keys()
        if exhausted:
            return dict(slot=slot,action="whole")
    return None


def survey():
    table = {}
    for n in ERAS:
        root = Path(f"records/e{n}")
        reports = decode(read(root/"duties.json"))
        pins = decode(read(root/"results.json"))["archives"]
        for b in "ab":
            arm = "baseretune"+b
            mode = "baseviable"+b
            path = root/(arm+".zip")
            require(digest(read(path))==pins[arm],"archive")
            for k,log in reports[arm].items():
                raw = read(Path("examples",root.name,k+".json"))
                order,_,calls = receipts(root,arm,k)
                with ZipFile(path) as z:
                    obj = decode(z.read(k+"/runs/job/objective.json"))
                require(obj["installation"]==runtime.adapter(mode).profile and
                        obj["limits"]==runtime.allocation(mode) and
                        obj["seed"]==runtime.OPERATING[mode][2] and decode(raw)==order,"condition")
                roles = log["roles"]
                require([x["slot"] for x in roles]==list(range(1,len(roles)+1)) and
                        len(set(x["target"] for x in roles[:2]))==2 and
                        all(calls[x["slot"]-1]["node"]=="piece" for x in roles),"different duties")
                table[f"{n}-{k}-{b}"] = dict(change=opportunity(roles),order=digest(raw),
                                             original=arm,mode=mode)
    require(len(table)==28 and sum(bool(x["change"]) for x in table.values())==10,"panel")
    return table


def run(base):
    panel = decode(read(ROOT/"panel.json"))
    saved = {}
    for label,entry in panel.items():
        if not entry["change"]:
            continue
        n,key,_ = label.split("-")
        raw = read(Path("examples","e"+n,key+".json"))
        require(digest(raw)==entry["order"],"changed order")
        mode = entry["mode"]
        p = base/label
        t,u = time.monotonic_ns(),cpu()
        stats = runtime.produce(p,raw,mode)
        require(runtime.verify(p,raw,mode)==stats,"verification")
        meter = dict(elapsed_ns=time.monotonic_ns()-t,cpu_ns=cpu()-u)
        book = decode(read(p/"runs/job/g3.json"))["material"]
        calls = [e["details"] for e in map(decode,read(p/"runs/job/events.jsonl").splitlines())
                 if e["event"]=="Inference"]
        saved[label] = dict(meter=meter,material=version(book),calls=calls)
        save_new(base/(label+".json"),encode(saved[label]))
        print(label,len(calls),flush=True)
    save_new(base/"live.json",encode(saved))


if __name__=="__main__":
    if sys.argv[1:]:
        run(Path(sys.argv[1]))
    else:
        sys.stdout.buffer.write(encode(survey()))
