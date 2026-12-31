"""After acceptance only. Matched local orders, no optimization or shipment."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import branching, construct
from cross_conditions242 import attach,score,trial
from study_outcome import receipts


def opportunities():
    for key in ("q1","q2"):
        for b in "ab":
            mode = "basereclaim"+b
            order,book,calls = receipts(Path("records/e247"),mode,key)
            row = next(d for d in book["attempts"] if d["plan"]["route"]=="isolateunit"
                       and d["plan"]["target"]!="all")
            target = row["plan"]["target"]
            draft = book["attempts"][row["base"]-1]
            require(construct.frontier(order,draft)[0]==target,"wrong target")
            yield "e247-"+key+"-"+mode,order,draft,target,calls[row["calls"]-1],row


def request(order,target):
    msg = branching.instructions(order,plan=dict(route="local",target=target))
    msg["start"] = "def "+target+"(xs):\n"
    msg["text"] += "\nOnly the function body remains to be completed. No other definitions."
    return msg


def run(folder,old=None):
    jobs = {}
    for key,order,draft,target,call,original in opportunities():
        draft["units"] = branching.files(draft["text"],draft["trace"]["calls"])
        entry, = [api for api in order["api"] if api["name"]==target]
        plain = request(order,target)
        require(plain==call["message"],"changed control")
        solo = request(dict(order,api=[entry]),target)
        repeat = dict(plain,text=plain["text"]+"\nAssigned output (order data): "+entry["purpose"])
        variants = [("solo",solo),("repeat",repeat)]
        messages = dict([("plain",plain),*(variants if key.endswith("a") else reversed(variants))])
        existing = "plain"
        def assemble(response):
            return attach(order,draft,target,call,response)
        require(assemble(call["response"]["text"])==original["text"] and call["maximum"]==1600,
                "different local base")
        rows = {}
        jobs[key] = dict(base=version(draft["text"]),target=target,slot=original["calls"],rows=rows)
        for k,msg in messages.items():
            if k==existing:
                record = dict(product=original["text"],public=original["screen"],input=call["count"],
                              output=call["response"]["output"],seed=call["seed"])
                entry = dict(record=record,origin="production")
            else:
                p = folder/(key+"-"+k)
                prior = old[key]["rows"][k] if old is not None else decode(read(p)) if p.exists() else None
                if old is not None or p.exists():
                    require(isinstance(prior,dict) and isinstance(prior.get("record"),dict)
                            and prior["record"].get("events"),"missing prior recording")
                t = cpu()
                record = trial(encode(order),p.name,(msg,call["seed"]),prior and prior["record"],
                               record_unusable=True,maximum=1600,assemble=assemble,arm="baseunit")
                entry = dict(record=record,origin="new",cpu_ns=prior["cpu_ns"] if prior else cpu()-t)
                if prior is None:
                    save_new(p,encode(entry))
                    print(p.name,flush=True)
            require(record["seed"]==call["seed"],"seed mismatch")
            uses = record["public"].get("layout",{}).get(target)
            rows[k] = dict(entry,message=version(msg),calls=uses and uses["uses"],
                           score=score(order,draft,target,record["product"],record["public"],
                                       record["input"]+record["output"]))
    require(old is None or encode(old)==encode(jobs),"changed diagnosis")
    return jobs


def assess(jobs,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    scores = {}
    for key,order,draft,target,call,orig in opportunities():
        era,q,_ = key.split("-")
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        cases = decode(snapshot(private/era/"exam",pins)[q+".exam.json"])
        before = outcomes(order,draft["text"],cases)
        rows = scores[key] = dict(prior=len(before),variants={})
        for k,item in jobs[key]["rows"].items():
            after = outcomes(order,item["record"]["product"],cases)
            rows["variants"][k] = None if after is None else dict(
                passed=len(after),gained=len(after-before),lost=len(before-after))
    return scores


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    p = Path(path)
    if action=="run":
        p.mkdir(exist_ok=True)
        save_new(p/"brief.json",encode(run(p)))
    else:
        data = decode(read(p))
        require(action in ("check","assess") and isinstance(data,dict),"invalid comparison")
        sys.stdout.buffer.write(encode(run(p.parent,data) if action=="check" else assess(run(p.parent,data),Path(args[0]))))
