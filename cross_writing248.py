"""Replay matched passage edits from public production records. No acceptance path."""
from pathlib import Path
import sys
from zipfile import ZipFile

from bench_playbook import cpu
from cpe.plant import decode, digest, encode, read, require, save_new, version
from cpe.studio import instruments as io, purpose, runtime
from cpe.studio.lineage import Lineage
from cross_e108 import trial
from paired_purpose import intervention
from study_outcome import receipts


ARCHIVES = {
    "e130": "d97ae051df6a4cd797800674d4ffbb1409703cf12e857bf145788ab31c9a89c1",
    "e131": "567c309adcad957994ed3a2f0d4a4268ef6f64f4453b76b5542a4d40b3f8a015",
}
CASES = (("e130","purpose","n1",6,"4"), ("e130","purpose","n3",6,"2"),
         ("e131","respond","p2",5,"11"))


def opportunities():
    for era,mode,key,slot,unit in CASES:
        root = Path("records")/era
        path = root/(mode+".zip")
        require(digest(read(path))==ARCHIVES[era],"changed production archive")
        with ZipFile(path) as archive:
            objective = decode(archive.read(key+"/runs/job/objective.json"))
        require(objective["mode"]==mode and objective["installation"]==runtime.adapter("pivot").profile
                and objective["limits"]==runtime.allocation("pivot"),"different installation")
        order,book,calls = receipts(root,mode,key)
        raw = read(Path("examples")/era/(key+".json"))
        require(decode(raw)==order and order["kind"]=="argument","changed order")
        graph = Lineage(**book["trial_graph"])
        graph.check()
        pair,state,_ = intervention(raw,graph,book,calls)
        original = book["attempts"][1]
        call = calls[slot-1]
        require(pair["actual"]=="patch" and state["estimate"]["unit"]==unit
                and original["calls"]==slot and call["seed"]==pair["seed"]
                and purpose.writer(order,state,"patch")==call["message"]
                and purpose.apply(order,state,"patch",call["response"]["text"])==original["text"]
                and io.incident(order,original["text"])==original["screen"],"unmatched patch")
        yield era+"-"+key,order,state,call,original


def sample(path,order,state,plan,previous,replay):
    if replay:
        require(isinstance(previous,dict) and isinstance(previous.get("record"),dict)
                and previous["record"].get("events"),"missing recording")
    start = cpu()
    record = trial(encode(order),path.name,plan,previous["record"] if replay else None,
                   maximum=840,record_unusable=True,
                   assemble=lambda text: purpose.apply(order,state,"patch",text))
    ticks = previous["cpu_ns"] if replay else cpu()-start
    require(type(ticks) is int and ticks>0,"missing CPU measurement")
    item = dict(record=record,cpu_ns=ticks)
    if replay:
        require(encode(previous)==encode(item),"changed recording")
    else:
        save_new(path,encode(item))
        print(path.name,flush=True)
    return item


def cost(call,msg,seed,record):
    adapter = runtime.adapter("pivot")
    reply = call["response"]
    require(call["state"]=="ok" and call["device"]==adapter.profile["id"]
            and call["message"]==msg and reply["prompt"]==version(adapter.prompt(msg))
            and call["seed"]==reply["seed"]==record["seed"]==seed
            and call["maximum"]==840 and call["elapsed_ns"]>0
            and call["count"]==reply["input"]==record["input"]>0
            and 0<=record["output"]==reply["output"]<=840,"inconsistent inference")
    return dict(calls=1,input=record["input"],output=record["output"],inference_ns=call["elapsed_ns"])


def run(folder,old=None):
    jobs,totals = {},{}
    for i,(name,order,state,call,original) in enumerate(opportunities()):
        plain,seed = call["message"],call["seed"]
        estimate = state["estimate"]
        additions = [("g1","Original request (order data)\n"+order["request"]),
                     ("g2","Proposed next step (fallible hypothesis)\n"+estimate["next"])]
        record = dict(product=original["text"],public=original["screen"],input=call["count"],
                      output=call["response"]["output"],seed=seed,call=call)
        rows = {"plain":dict(record=record,cost=cost(call,plain,seed,record))}
        jobs[name] = dict(g1=version(order),draft=state["text"],target=estimate["unit"],
                          slot=original["calls"],rows=rows)
        for label,extra in (reversed(additions) if i%2 else additions):
            msg = dict(plain,text=plain["text"]+"\n"+extra)
            path = folder/(name+"-"+label)
            replay = old is not None or path.exists()
            if old is not None:
                stored = old["jobs"][name]["rows"][label]
                prior = dict(record=stored["record"],cpu_ns=stored["cost"]["cpu_ns"])
            else:
                prior = decode(read(path)) if replay else None
            item = sample(path,order,state,(msg,seed),prior,replay)
            record = item["record"]
            event, = [e["details"] for e in record["events"] if e["event"]=="Inference"]
            spent = cost(event,msg,seed,record)
            spent.update(cpu_ns=item["cpu_ns"],wall_ns=record["wall_ns"])
            rows[label] = dict(record=record,cost=spent)
        for label,row in rows.items():
            total = totals.setdefault(label,{})
            for field,value in row["cost"].items():
                total[field] = total.get(field,0)+value
    result = dict(jobs=jobs,totals=totals)
    require(old is None or encode(result)==encode(old),"writing replay drift")
    return result


if __name__=="__main__":
    action,filename = sys.argv[1:]
    path = Path(filename)
    if action=="run":
        path.mkdir(exist_ok=True)
        require(not (path/"writing.json").exists(),"already recorded")
        save_new(path/"writing.json",encode(run(path)))
    else:
        require(action=="check","unknown action")
        old = decode(read(path))
        require(isinstance(old,dict),"missing comparison")
        sys.stdout.buffer.write(encode(run(path.parent,old)))
