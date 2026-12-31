"""Post-seal paired component creation with or without accumulated observations."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, instruments, salvage, workshop
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts
from study_recovery230 import evaluate, split

ROOT = Path("records/e230")


def create(order, target, live, prefix, seed, label, old):
    head = "def "+target+"(xs):\n"
    msg = branching.instructions(order,plan=dict(target=target,route="local"))
    msg["start"] = head
    cases = zip(*(d["trace"]["conditions"] for d in prefix),strict=True)
    conflict = next(rows for rows in cases if rows[0]["name"]==target and
                    all(r["result"] not in ("passed","unobserved") for r in rows))
    require(len({r["id"] for r in conflict})==1,"mismatched cases")
    if "history" in label:
        facts = list(dict.fromkeys(r["result"] for r in conflict))
        msg["text"] += ("\nAll previous versions failed this public case. Distinct observations: "+
                        instruments.compact(facts).replace("<|","< |"))
    msg["text"] += "\nOnly the function body remains to be completed. No other definitions."

    def build(reply):
        raw = reply if reply.lstrip().startswith(head.rstrip()) else head+reply
        return content(workshop.combine(live,target,content(raw,order)),order)

    result = trial(encode(order),label,(msg,seed),old["call"] if old else None,
                   arm="baseunit",maximum=1600,assemble=build,record_unusable=True)
    t = branching.trace(order,result["public"])
    units = branching.files(result["product"],t["calls"])
    candidate = dict(text=result["product"],trace=t,units=units)
    changed = {n for n in units.keys()|live["units"].keys() if units.get(n)!=live["units"].get(n)}
    keep = changed=={target} and salvage.observed(candidate) and (
        set(t["passed"])>set(live["trace"]["passed"]))
    row = dict(base=version(live["text"]),target=target,case=conflict[0]["id"],call=result,
               selected=keep,public=t["passed"])
    return row,candidate if keep else live


def run(folder,prior=None,exam=None):
    rows,grades = {},{}
    frozen = decode(read(ROOT/"recovery.json"))
    if exam:
        from studio_evidence import snapshot
        from study_movement153 import outcomes
        tests = decode(snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])["q1.exam.json"])
    for block in "ab":
        order,book,calls = receipts(ROOT,"basealone"+block,"q1")
        prefix = [evaluate(order,next(split(order,d))[1]) for d in book["attempts"][:3]]
        require(all(salvage.observed(x) and r["product"]==version(x["text"]) and r["selected"]==i
                    for i,(x,r) in enumerate(zip(prefix,frozen[block+"-first"][:3],strict=True),1)),
                "changed prefix")
        base = prefix[-1]
        names = sorted(base["units"],key=lambda n:sum(
            r["result"]=="passed" and r["name"]==n for r in base["trace"]["conditions"]))
        if exam:
            all_units = [s for d in book["attempts"] for _,s in split(order,d)]
            pool = set().union(*(outcomes(order,t,tests) for t in all_units))
            start = set().union(*(outcomes(order,d["text"],tests) for d in prefix))
        for arm in (("plain","history") if block=="a" else ("history","plain")):
            live = base
            for i,name in enumerate(names,3):
                label = block+"-"+arm+"-"+str(i+1)
                path = folder/label
                old = prior[label] if prior is not None else decode(read(path)) if path.exists() else None
                require((prior is None and not path.exists()) or (old and old["call"]["events"]),
                        "missing recording")
                before = live
                row,live = create(order,name,live,prefix,calls[i]["seed"],label,old)
                if old is None:
                    save_new(path,encode(row))
                    print(label,"saved",flush=True)
                else:
                    require(encode(old)==encode(row),"replay drift")
                rows[label] = row
                if exam:
                    def counts(text):
                        h = outcomes(order,text,tests)
                        if h is not None:
                            return dict(passed=len(h),new_over_prefix=len(h-start),new_over_all=len(h-pool),
                                        gained=len(h-prev),lost=len(prev-h))
                    prev = outcomes(order,before["text"],tests)
                    grades[label] = dict(proposed=counts(row["call"]["product"]),kept=counts(live["text"]))
    require(prior is None or rows==prior,"coverage")
    return grades if exam else rows


if __name__=="__main__":
    action,file,*args = sys.argv[1:]
    p = Path(file)
    if action=="run":
        p.mkdir(exist_ok=True)
        save_new(p/"continuation.json",encode(run(p)))
    else:
        require(action in ("check","assess") and len(args)==int(action=="assess"),"action")
        saved = decode(read(p))
        require(type(saved) is dict,"recording")
        sys.stdout.buffer.write(encode(run(p.parent,saved,*map(Path,args))))
