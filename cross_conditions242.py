"""Fit small local conditions using only public checks and matched archived calls."""
from pathlib import Path
import sys
from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, conditions, construct, workshop
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts

SETS = {"search":[("e241","q1"),("e241","q2")],
        "select":[("e238","q1"),("e239","q1")]}
VARIANTS = ["role","example","both"]


def starts(group):
    for era,key in SETS[group]:
        for b in "ab":
            order,book,calls = receipts(Path("records")/era,"basereclaim"+b,key)
            attempts = book["attempts"]
            row = next(d for d in attempts if d["plan"]["target"]!="all")
            active = attempts[row["base"]-1]
            active["units"] = branching.files(active["text"],active["trace"]["calls"])
            target = row["plan"]["target"]
            call = calls[row["calls"]-1]
            msg = branching.instructions(order,plan=dict(route="local",target=target))
            msg.update(start="def "+target+"(xs):\n")
            msg["text"] += "\nOnly the function body remains to be completed. No other definitions."
            require(call["message"]==msg and call["maximum"]==1600
                    and construct.frontier(order,active)[0]==target,"matched local opportunity")
            yield "-".join([era,key,b]),order,active,target,call,row


def attach(order,active,target,call,reply):
    head = call["message"]["start"]
    source = reply if reply.lstrip().startswith(head.rstrip()) else head+reply
    return content(workshop.combine(active,target,content(source,order)),order)


def score(order,base,target,product,public,ntok):
    before = set(base["trace"]["passed"])
    trace = branching.trace(order,public)
    new = set(trace["passed"])
    units = branching.files(product,trace["calls"])
    viable = bool(units and all(c["result"]!="unobserved" for c in trace["conditions"])
                  and units.keys()==base["units"].keys()
                  and all(k==target or base["units"][k]==v for k,v in units.items()))
    return dict(public=sorted(new),gain=len(new-before) if viable and before<=new else 0,
                viable=viable,closed=viable and public["verdict"]=="Pass",
                product=version(product),tokens=ntok)


def rank(rows,labels):
    def key(label):
        results = [r["scores"][label] for r in rows.values()]
        return [sum(x["closed"] for x in results),sum(x["gain"] for x in results),
                sum(x["viable"] for x in results),-sum(x["tokens"] for x in results)]
    return sorted(labels,key=key,reverse=True)


def run(directory,old=None):
    out = {}
    labels = VARIANTS
    for group in SETS:
        rows = {}
        for name,order,draft,target,call,base in starts(group):
            def assemble(reply):
                return attach(order,draft,target,call,reply)
            require(assemble(call["response"]["text"])==base["text"],"changed starting intervention")
            entries = {}
            scores = {"plain":score(order,draft,target,base["text"],base["screen"],call["count"]+call["response"]["output"])}
            for variant in (labels if name.endswith("a") else reversed(labels)):
                msg = conditions.apply(call["message"],draft,target,variant)
                p = directory/(name+"-"+variant)
                prior = old[group]["rows"][name]["entries"][variant] if old is not None else decode(read(p)) if p.exists() else None
                if old is not None or prior is not None or p.exists():
                    require(isinstance(prior,dict) and isinstance(prior.get("record"),dict)
                            and prior["record"].get("events"),"missing transcript")
                start = cpu()
                data = trial(encode(order),p.name,(msg,call["seed"]),prior and prior["record"],
                             record_unusable=True,maximum=1600,assemble=assemble,arm="baseunit")
                entries[variant] = dict(record=data,cpu_ns=prior["cpu_ns"] if prior else cpu()-start)
                scores[variant] = score(order,draft,target,data["product"],data["public"],data["input"]+data["output"])
                if not prior:
                    save_new(p,encode(entries[variant]))
                    print(p.name,flush=True)
            rows[name] = dict(base=version(draft["text"]),call=base["calls"],target=target,
                              initial=draft["trace"]["passed"],scores=scores,entries=entries)
        ordered = rank(rows,labels)
        out[group] = dict(rows=rows,rank=ordered,including_control=rank(rows,["plain",*labels]))
        labels = ordered[:2]
    out["test_condition"] = labels[0]
    require(old is None or encode(out)==encode(old),"tuning drift")
    return out


if __name__=="__main__":
    action,path = sys.argv[1:]
    folder = Path(path)
    if action=="run":
        folder.mkdir(exist_ok=True)
        save_new(folder/"trials.json",encode(run(folder)))
    else:
        data = decode(read(folder))
        require(action=="check" and isinstance(data,dict),"missing check input")
        sys.stdout.buffer.write(encode(run(folder.parent,data)))
