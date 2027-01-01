"""Matched public trials. Evaluation after freezing is a separate invocation."""
from pathlib import Path
import sys
from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, conditions, construct
from cross_brief247 import request
from cross_conditions242 import attach, rank, score, trial
from study_outcome import receipts

GROUPS = {"search":"e247","select":"e243"}
CANDIDATES = ["repeat","front","order"]


def jobs(era):
    for key in ("q1","q2"):
        for start in "ab":
            arm = "basereclaim"+start
            order,book,calls = receipts(Path("records")/era,arm,key)
            row = next(d for d in book["attempts"] if d["plan"]["route"]=="isolateunit"
                       and d["plan"]["target"]!="all")
            draft = book["attempts"][row["base"]-1]
            target = row["plan"]["target"]
            call = calls[row["calls"]-1]
            draft["units"] = branching.files(draft["text"],draft["trace"]["calls"])
            require(construct.frontier(order,draft)[0]==target and call["maximum"]==1600
                    and request(order,target)==call["message"],"unexpected local duty")
            require(attach(order,draft,target,call,call["response"]["text"])==row["text"],
                    "unmatched baseline")
            yield "-".join([era,key,arm]),order,draft,target,call,row


def run(folder,old=None):
    archive = decode(read(Path("records/e247/brief.json")))
    out = {}
    labels = CANDIDATES
    for group,era in GROUPS.items():
        rows = {}
        for name,order,draft,target,call,base in jobs(era):
            def assemble(reply):
                return attach(order,draft,target,call,reply)
            plain = call["message"]
            scores = {"plain":score(order,draft,target,base["text"],base["screen"],
                                    call["count"]+call["response"]["output"])}
            items = {}
            options = [*labels,"pad","solo"] if group=="search" else labels
            for label in options if name.endswith("a") else reversed(options):
                key = name+"-"+label
                path = folder/key
                archived = group=="search" and label in ("repeat","solo")
                if label=="pad":
                    extra = archive[name]["rows"]["repeat"]["record"]["input"]-call["count"]
                    msg = dict(plain,text=plain["text"]+" ."*extra)
                elif label=="solo":
                    msg = request(dict(order,api=[a for a in order["api"] if a["name"]==target]),target)
                else:
                    msg = conditions.assignment(plain,order,target,label)
                require(msg!=plain,"unchanged condition")
                if archived:
                    previous = archive[name]["rows"][label]
                elif old is not None:
                    previous = old[group]["rows"][name]["items"][label]
                elif path.exists():
                    previous = decode(read(path))
                else:
                    previous = None
                if old is not None or archived or path.exists():
                    require(isinstance(previous,dict) and isinstance(previous.get("record"),dict)
                            and previous["record"].get("events"),"missing recording")
                start = cpu()
                record = trial(encode(order),key,(msg,call["seed"]),previous and previous["record"],
                               record_unusable=True,maximum=1600,assemble=assemble,arm="baseunit")
                ticks = previous["cpu_ns"] if previous else cpu()-start
                if archived:
                    require(record==previous["record"] and previous["message"]==version(msg),
                            "changed historical request")
                items[label] = dict(record=record,cpu_ns=ticks,from_archive=archived,message=version(msg))
                scores[label] = score(order,draft,target,record["product"],record["public"],
                                      record["input"]+record["output"])
                if previous is None:
                    save_new(path,encode(items[label]))
                    print(key,flush=True)
            rows[name] = dict(base=version(draft["text"]),target=target,slot=base["calls"],
                              initial=draft["trace"]["passed"],items=items,scores=scores,
                              plain_input=call["count"],plain_elapsed=call["elapsed_ns"])
        ordered = rank(rows,labels)
        out[group] = dict(rows=rows,ranking=ordered,including_control=rank(rows,["plain",*labels]))
        labels = ordered[:2]
    out["selected"] = labels[0]
    require(old is None or encode(old)==encode(out),"assignment trial drift")
    return out


def assess(data,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    result = {}
    for group,era in GROUPS.items():
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        sealed = snapshot(private/era/"exam",pins)
        for name,order,draft,target,call,base in jobs(era):
            cases = decode(sealed[name.split("-")[1]+".exam.json"])
            before = outcomes(order,draft["text"],cases)
            products = {k:v["record"]["product"] for k,v in data[group]["rows"][name]["items"].items()}
            row = result[name] = dict(prior=len(before),variants={})
            for label,source in dict(plain=base["text"],**products).items():
                after = outcomes(order,source,cases)
                row["variants"][label] = None if after is None else dict(
                    passed=len(after),gained=len(after-before),lost=len(before-after))
    return result


if __name__=="__main__":
    action,filename,*args = sys.argv[1:]
    path = Path(filename)
    if action=="run":
        path.mkdir(exist_ok=True)
        require(not (path/"trials.json").exists(),"already recorded")
        save_new(path/"trials.json",encode(run(path)))
    else:
        prior = decode(read(path))
        require(action in ("check","assess") and isinstance(prior,dict),"invalid replay")
        result = run(path.parent,prior)
        sys.stdout.buffer.write(encode(result if action=="check" else assess(result,Path(args[0]))))
