"""After matching-tag replay, compare retained work, investigation and actual delivery."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, require, version
from cpe.studio.prototypes import source_index
from study_freedom import summarize


def path(root, mode, key):
    """No private rubric or reviewer prose is available to this report."""
    row = summarize(root)["orders"][key][mode]
    summary = decode((root/"results.json").read_bytes())
    grades = summary["arms"][mode][key]["grades"]
    with ZipFile(root/(mode+".zip")) as z:
        raw = z.read(key+"/input.json")
        order = decode(raw)
        work = decode(z.read(key+"/runs/job/g3.json"))["material"]
        obj = decode(z.read(key+"/runs/job/objective.json"))
        events = list(map(decode,z.read(key+"/runs/job/events.jsonl").splitlines()))
    filename = key+(".exam.json" if order["kind"]=="maintenance" else ".exam.md")
    calls = [e["details"] for e in events if e["event"]=="Inference"]
    common = dict(order=digest(raw), exam=summary["criteria"][filename],
                  equipment=version(obj["installation"]), budget=row["limits"],seed=obj["seed"])
    evidence = []
    trials = []
    book = work["attempts"] if work else []
    selected = 0
    decisions = []
    for i,item in enumerate(book,1):
        g = grades["trial"+str(i)]
        require(digest(item["text"].encode())==g["product"],"wrong product")
        d = item.get("development",{})
        f = d.get("finding",{})
        view = f.get("state")
        if view is not None:
            require(view["retained"]==selected and view["draft"]==book[selected-1]["text"][:1600],
                    "diagnosed a different product")
        outcome = dict(held_before=selected,held_after=item["selected"],public=item["screen"]["verdict"],
                       accepted=g["passed"],split=len(set(g["votes"]))>1,repeat=item["repeat"],
                       action=f.get("action","direct"),calls=item["calls"],tools=item["tools"])
        if "evidence" in f:
            payload = f["evidence"]
            signal = version(payload)
            outcome.update(previously_seen=signal in evidence,measurement=signal,
                           references=d["refs"],active_at_join=bool(d["lease"]))
            evidence.append(signal)
            if order["kind"]=="writing":
                ids = set(d["refs"])
                additions = f.get("added",[])
                new = [k for k,r in payload.items() if any(
                    (r["quote"],r["file"])==(p["quote"],p["file"]) for p in additions)]
                if "selection" in f:
                    base = source_index(order,f["selection"])
                    require(len(new)==len(additions) and len(base)+len(new)==len(payload)
                            and all(payload[k]==v for k,v in base.items()),"selection drift")
                outcome.update(observed_sources=sorted({x["file"] for x in payload.values()}),
                               added=new,linked_additions=sorted(set(new)&ids),
                               cited_sources=sorted({payload[x]["file"] for x in ids}))
        if selected:
            before = book[selected-1]["text"]
            outcome["copied_lines"] = len(set(item["text"].splitlines()) & set(before.splitlines()))
        selected = item["selected"]
        decisions.append(grades["trial"+str(selected)]["passed"])
        trials.append(outcome)
    opening = version({k:calls[0].get(k) for k in
                       ("node","device","message","maximum","seed","response")}) if calls else None
    marks = {v["product"]:v for v in grades.values()}
    trajectory = dict(first=row["first"],delivered=row["delivered"],trials=trials,kept=decisions,
                      any_correct=any(x["accepted"] for x in trials),
                      resources=row["resources"],opening=opening)
    return common,trajectory,marks


def compare(a,b):
    contract,left,previous = path(*a)
    other,right,current = path(*b)
    require(contract==other,"different contracts")
    shared = sorted(previous.keys() & current.keys())
    matched = bool(shared and left["opening"] and left["opening"]==right["opening"])
    agree = all(previous[k]==current[k] for k in shared)
    saved = bool(not left["delivered"] and right["delivered"] and right["first"] is False)
    lost = bool(left["delivered"] and not right["delivered"])
    return dict(contract=contract,control=left,treatment=right,same_initial_call=matched,
                common_products=len(shared),same_grades=agree,additional_rescue=saved,
                lost_delivery=lost,unselected_success=right["any_correct"] and not right["delivered"])


def study():
    root = Path("records/e88")
    new = {k:compare((root,"spacious",k),(root,"frontier",k))
           for k in summarize(root)["orders"]}
    known = compare((Path("records/e87"),"recover","writing"),
                    (Path("records/e88x"),"frontier","writing"))
    return dict(new=new,known=known)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
