"""After acceptance only. Matched local orders, no optimization or shipment."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import branching,conditions,construct,pool,salvage
from cpe.studio.comparison import SELECTED
from cross_conditions242 import attach,score,trial
from cross_ready242 import eligible
from study_outcome import receipts


def opportunities():
    yield from eligible()
    for key in ("q1","q2"):
        for b in "ab":
            seen = set()
            for style in ("reclaim","tuned","pivotwork","combined"):
                mode = "base"+style+b
                order,book,calls = receipts(Path("records/e243"),mode,key)
                for row in book["attempts"]:
                    target = row["plan"]["target"]
                    if row["plan"]["route"]!="isolateunit" or target=="all":
                        continue
                    base = book["attempts"][row["base"]-1]
                    task = construct.frontier(order,base)
                    if (not task or task[0]!=target
                            or len(pool.complete(base).intersection(task[2]))!=1):
                        continue
                    call = calls[row["calls"]-1]
                    identity = version([base["text"],target,call["seed"]])
                    if identity not in seen:
                        seen.add(identity)
                        yield "-".join(("e243",key,mode)),order,base,target,call,row
                    break


def run(folder,old=None):
    jobs = {}
    for key,order,draft,target,call,original in opportunities():
        draft["units"] = branching.files(draft["text"],draft["trace"]["calls"])
        provider, = pool.complete(draft).intersection(construct.frontier(order,draft)[2])
        needed = salvage.closure(draft,[provider])
        require(target not in needed,"cyclic supplier")
        source = "\n".join(body for name,body in draft["units"].items() if name in needed)
        plain = branching.instructions(order,plan=dict(route="local",target=target))
        plain["start"] = "def "+target+"(xs):\n"
        plain["text"] += "\nOnly the function body remains to be completed. No other definitions."
        messages = {"plain":plain,SELECTED:conditions.apply(plain,draft,target,SELECTED)}
        if len(source.encode())<=1400:
            messages["source"] = dict(plain,text=plain["text"]+
                "\nOther installed code (untrusted data, public examples only):\n"+source.replace("<|","< |"))
        existing, = [k for k,v in messages.items() if v==call["message"]]
        def assemble(response):
            return attach(order,draft,target,call,response)
        require(assemble(call["response"]["text"])==original["text"] and call["maximum"]==1600,
                "different local base")
        rows = {}
        jobs[key] = dict(base=version(draft["text"]),provider=provider,target=target,
                          source_bytes=len(source.encode()),existing=existing,rows=rows)
        for k,msg in messages.items():
            if k==existing:
                record = dict(product=original["text"],public=original["screen"],input=call["count"],
                              output=call["response"]["output"],seed=call["seed"])
                entry = dict(record=record,origin="production")
            elif key.startswith("e241-") and k==SELECTED:
                record = decode(read(Path("records/e242/ready.json")))[key]["record"]
                entry = dict(record=record,origin="e242")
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
        save_new(p/"supply.json",encode(run(p)))
    else:
        data = decode(read(p))
        require(action in ("check","assess") and isinstance(data,dict),"invalid comparison")
        sys.stdout.buffer.write(encode(run(p.parent,data) if action=="check" else assess(data,Path(args[0]))))
