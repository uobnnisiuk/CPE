"""Known runs from the start and a separate, one-slot diagnostic outside that scope."""
from pathlib import Path
from zipfile import ZipFile
import sys
import time
from bench_playbook import cpu
from cpe.plant import decode,digest,encode,read,require,save_new,version
from cpe.studio import construct,runtime
from cross_use271 import diagnose,score
from study_margin272 import ROOT,receipts,scan


def cases():
    panel = decode(read(ROOT/"margin.json"))
    require(panel==scan(),"changed opportunity set")
    for label,x in panel.items():
        if x["group"]!="duties":
            continue
        n,k,m = label.split("-")
        path = Path("records/e"+n)
        mode = ("baseearlyanchor" if m[:-1]=="baseviable" else "baseanchor")+m[-1]
        raw = read(Path("examples/e"+n,k+".json"))
        arc = path/(m+".zip")
        require(digest(read(arc))==decode(read(path/"results.json"))["archives"][m],"archive")
        with ZipFile(arc) as z:
            obj = decode(z.read(k+"/runs/job/objective.json"))
            require(obj["installation"]==runtime.adapter(mode).profile and
                    obj["limits"]==runtime.allocation(mode) and obj["seed"]==runtime.OPERATING[mode][2]
                    and raw==z.read(k+"/input.json"),"changed settings")
        run = bool(x["recovery"] and x["recovery"]["reason"]=="whole")
        yield label,raw,mode,run


def run(base):
    base.mkdir(mode=0o700)
    jobs = {}
    for label,raw,mode,changed in cases():
        if not changed:
            continue
        unit = base/label
        start,begin = time.monotonic_ns(),cpu()
        stats = runtime.produce(unit,raw,mode)
        require(runtime.verify(unit,raw,mode)==stats,"verification")
        cost = dict(wall_ns=time.monotonic_ns()-start,cpu_ns=cpu()-begin)
        room = unit/"runs/job"
        job = decode(read(room/"g3.json"))["material"]
        calls = [e["details"] for e in map(decode,read(room/"events.jsonl").splitlines())
                 if e["event"]=="Inference"]
        jobs[label] = dict(mode=mode,material=version(job),meter=cost,calls=calls)
        save_new(base/(label+".json"),encode(jobs[label]))
        print(label,len(calls),flush=True)
    require(len(jobs)==3,"missing runs")
    save_new(base/"live.json",encode(jobs))


def other():
    for label,x in scan().items():
        n,k,m = label.split("-")
        if m[:-1]=="basereclaim" and x["recovery"] and x["recovery"]["reason"]=="whole":
            order,book,calls = receipts(Path("records/e"+n),m,k)
            d, = [a for a in book["attempts"] if a["plan"]["route"]=="reclaim"]
            yield n,k,m,order,calls,d,construct.frontier(order,d)


if __name__=="__main__":
    action,base,*rest = sys.argv[1:]
    path = Path(base)
    if action=="run":
        run(path)
    elif action=="contrast":
        path.mkdir(mode=0o700)
        save_new(path/"other.json",encode(diagnose(path,opportunities=other,expected=4)))
    else:
        require(action in ("check","score"),"operation")
        data = diagnose(path.parent,decode(read(path)),opportunities=other,expected=4)
        sys.stdout.buffer.write(encode(data if action=="check" else score(data,Path(rest[0]))))
