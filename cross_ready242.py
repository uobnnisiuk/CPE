"""Additional calibrated opportunities. An available sibling is not a known-correct oracle."""
from pathlib import Path
import sys
from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import conditions, construct, pool
from cpe.studio.comparison import SELECTED
from cross_conditions242 import attach, score, starts, trial
from study_outcome import receipts


def eligible():
    # Existing control trajectories only. Never inspect an independent score.
    for key in ("q1","q2"):
        for block in "ab":
            seen = set()
            for style in ("reclaim","reframe"):
                mode = "base"+style+block
                order,book,calls = receipts(Path("records/e241"),mode,key)
                drafts = book["attempts"]
                for row in drafts:
                    target = row["plan"]["target"]
                    if target=="all":
                        continue
                    base = drafts[row["base"]-1]
                    task = construct.frontier(order,base)
                    if not task or target!=task[0] or not pool.complete(base).intersection(task[2]):
                        continue
                    call = calls[row["calls"]-1]
                    signature = version([base["text"],call["message"],call["seed"]])
                    if signature not in seen:
                        seen.add(signature)
                        yield "-".join(("e241",key,mode)),order,base,target,call,row
                    break


def run(folder,old=None):
    from cpe.studio import branching
    rows = {}
    for name,order,draft,target,call,base in eligible():
        draft["units"] = branching.files(draft["text"],draft["trace"]["calls"])
        def assemble(raw):
            return attach(order,draft,target,call,raw)
        require(assemble(call["response"]["text"])==base["text"],"starting intervention mismatch")
        plain = call["message"]
        msg = conditions.apply(plain,draft,target,SELECTED)
        require(msg!=plain and call["maximum"]==1600,"unchanged condition")
        p = folder/name
        prior = old[name] if old is not None else decode(read(p)) if p.exists() else None
        if old is not None or prior is not None or p.exists():
            require(isinstance(prior,dict) and isinstance(prior.get("record"),dict)
                    and prior["record"].get("events"),"missing transcript")
        start = cpu()
        data = trial(encode(order),name,(msg,call["seed"]),prior and prior["record"],
                     record_unusable=True,maximum=1600,assemble=assemble,arm="baseunit")
        rows[name] = dict(record=data,cpu_ns=prior["cpu_ns"] if prior else cpu()-start,
                          base=version(draft["text"]),target=target,condition=SELECTED,
                          plain=score(order,draft,target,base["text"],base["screen"],
                                      call["count"]+call["response"]["output"]),
                          changed=score(order,draft,target,data["product"],data["public"],data["input"]+data["output"]))
        if not prior:
            save_new(p,encode(rows[name]))
            print(name,flush=True)
    require(rows and (old is None or encode(old)==encode(rows)),"replay changed")
    return rows


def assess(root,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    comparison = decode(read(root/"trials.json"))
    ready = decode(read(root/"ready.json"))
    results = {}
    for group in ("search","select","ready"):
        for name,order,base,target,_,plain in (eligible() if group=="ready" else starts(group)):
            era,key,_ = name.split("-")
            pins = decode(read(Path("records")/era/"results.json"))["criteria"]
            tests = decode(snapshot(private/era/"exam",pins)[key+".exam.json"])
            rows = results[name] = {}
            prior = outcomes(order,base["text"],tests)
            text = {"plain":plain["text"]}
            if group=="ready":
                text[SELECTED] = ready[name]["record"]["product"]
            else:
                for label,entry in comparison[group]["rows"][name]["entries"].items():
                    text[label] = entry["record"]["product"]
            for label,source in text.items():
                passed = outcomes(order,source,tests)
                s = rows[label] = dict(product=version(source),prior=len(prior) if prior is not None else None,
                                       passed=len(passed) if passed is not None else None)
                if passed is not None and prior is not None:
                    s.update(gained=len(passed-prior),lost=len(prior-passed))
    return results


if __name__=="__main__":
    action,target,*args = sys.argv[1:]
    p = Path(target)
    if action=="run":
        p.mkdir(exist_ok=True)
        save_new(p/"ready.json",encode(run(p)))
    else:
        require(action in ("check","assess"),"unknown action")
        if action=="check":
            data = decode(read(p))
            require(isinstance(data,dict),"missing check input")
            result = run(p.parent,data)
        else:
            result = assess(p,Path(args[0]))
        sys.stdout.buffer.write(encode(result))
