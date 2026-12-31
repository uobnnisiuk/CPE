"""Eligible matched bookings only. Select on public outcomes before independent assessment."""
from pathlib import Path
import sys
from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import branching,conditions,construct
from cross_conditions242 import attach,rank,score,trial
from cross_supply243 import opportunities
from study_outcome import receipts


def selection():
    for era,q in (("e234","q1"),("e239","q1")):
        for suffix in "ab":
            arm = "basereclaim"+suffix
            order,book,calls = receipts(Path("records")/era,arm,q)
            for row in book["attempts"]:
                target = row["plan"]["target"]
                if row["plan"]["route"]!="isolateunit" or target=="all":
                    continue
                base = book["attempts"][row["base"]-1]
                task = construct.frontier(order,base)
                if task and task[0]==target and conditions.reference(base,task):
                    yield "-".join((era,q,arm)),order,base,target,calls[row["calls"]-1],row
                    break


def run(folder,old=None):
    out = {}
    earlier = decode(read(Path("records/e243/supply.json")))
    for group,items in (("search",opportunities()),("select",selection())):
        rows = {}
        omitted = []
        for key,order,draft,target,call,original in items:
            draft["units"] = branching.files(draft["text"],draft["trace"]["calls"])
            task = construct.frontier(order,draft)
            require(task and task[0]==target and call["maximum"]==1600,"different scope")
            ref = conditions.reference(draft,task)
            if not ref:
                omitted.append(key)
                continue
            provider,units,source = ref
            plain = branching.instructions(order,plan=dict(route="local",target=target))
            plain["start"] = "def "+target+"(xs):\n"
            plain["text"] += "\nOnly the function body remains to be completed. No other definitions."
            if group=="search":
                old_plain = earlier[key]["rows"]["plain"]
                require(version(plain)==old_plain["message"] and old_plain["record"]["seed"]==call["seed"],
                        "different plain control")
                base = old_plain["record"]
                control = base["product"],base["public"],base["input"]+base["output"]
            else:
                require(plain==call["message"],"not an ordinary local request")
                control = original["text"],original["screen"],call["count"]+call["response"]["output"]
            def assemble(reply):
                return attach(order,draft,target,call,reply)
            require(assemble(call["response"]["text"])==original["text"],"mismatched retained version")
            entries = {}
            scores = {"plain":score(order,draft,target,*control)}
            rows[key] = dict(base=version(draft["text"]),slot=original["calls"],provider=provider,
                             units=units,source=version(source),target=target,entries=entries,scores=scores)
            for label in (("source","map") if key.endswith("a") else ("map","source")):
                msg = conditions.example(plain,source,label)
                path = folder/(key+"-"+label)
                if group=="search" and label=="source":
                    archive = earlier[key]
                    require(archive["base"]==version(draft["text"]) and archive["target"]==target
                            and archive["rows"][label]["message"]==version(msg),"reference drift")
                    data = archive["rows"][label]["record"]
                    entry = dict(reused=True)
                else:
                    prior = (old[group]["rows"][key]["entries"][label] if old is not None
                             else decode(read(path)) if path.exists() else None)
                    if old is not None or path.exists():
                        require(isinstance(prior,dict) and isinstance(prior.get("record"),dict)
                                and prior["record"].get("events"),"missing response")
                    start = cpu()
                    data = trial(encode(order),path.name,(msg,call["seed"]),prior and prior["record"],
                                 record_unusable=True,maximum=1600,assemble=assemble,arm="baseunit")
                    entry = dict(record=data,cpu_ns=prior["cpu_ns"] if prior is not None else cpu()-start)
                    if prior is None:
                        save_new(path,encode(entry))
                        print(path.name,flush=True)
                require(data["seed"]==call["seed"],"different seed")
                entries[label] = dict(entry,message=version(msg))
                scores[label] = score(order,draft,target,data["product"],data["public"],
                                      data["input"]+data["output"])
        require(rows,"no trial opportunity")
        if group=="search":
            require(set(rows)|set(omitted)==set(earlier),"missing development opportunity")
        else:
            omitted.extend(key for era in ("e234","e239") for b in "ab"
                           if (key:=era+"-q1-basereclaim"+b) not in rows)
        out[group] = dict(rows=rows,omitted=omitted,rank=rank(rows,["plain","source","map"]))
    out["variant"] = next(choice for choice in out["select"]["rank"] if choice!="plain")
    require(old is None or encode(old)==encode(out),"changed public selection")
    return out


def assess(data,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    results = {}
    for group,items in (("search",opportunities()),("select",selection())):
        for key,order,draft,target,call,original in items:
            draft["units"] = branching.files(draft["text"],draft["trace"]["calls"])
            if key in data[group]["omitted"]:
                continue
            era,q,_ = key.split("-")
            row = data[group]["rows"][key]
            pins = decode(read(Path("records")/era/"results.json"))["criteria"]
            bank = decode(snapshot(private/era/"exam",pins)[q+".exam.json"])
            before = outcomes(order,draft["text"],bank)
            grades = results[key] = dict(initial=None if before is None else len(before))
            for k,s in row["scores"].items():
                if k=="plain" and group=="select":
                    text = original["text"]
                elif k=="plain" or row["entries"][k].get("reused"):
                    text = decode(read(Path("records/e243/supply.json")))[key]["rows"][k]["record"]["product"]
                else:
                    text = row["entries"][k]["record"]["product"]
                require(version(text)==s["product"],"modified proposal")
                after = outcomes(order,text,bank)
                grades[k] = None if after is None else dict(passed=len(after),
                    new=None if before is None else len(after-before),
                    lost=None if before is None else len(before-after))
    return results


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    p = Path(path)
    if action=="run":
        p.mkdir(exist_ok=True)
        save_new(p/"trials.json",encode(run(p)))
    else:
        data = decode(read(p))
        require(action in ("check","assess") and isinstance(data,dict),"missing trial data")
        verified = run(p.parent,data)
        sys.stdout.buffer.write(encode(verified if action=="check" else assess(verified,Path(args[0]))))
