"""Known diagnostic. Replay only matching charged calls. Grade after freezing outputs."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, digest
from cross_continue227 import branch
from study_choices228 import history
from study_outcome import receipts
from study_workshop import ordered
from cpe.studio.lineage import Lineage


def progress(drafts, points, size):
    result = history(drafts,points,size)
    for i,(d,row) in enumerate(zip(drafts,result["trials"],strict=True)):
        hits,gaps = points[d["selected"]-1]
        seen = set().union(*(v for v,_ in points[:i]))
        unknown = set().union(*(g for _,g in points[:i]))
        row.update(call=d["calls"],route=d["plan"]["route"],
                   retained_new=len(hits-seen-unknown) if not gaps else None,
                   retained_missed=len(seen-hits) if not gaps else None,
                   previous_best=max((len(v) for v,g in points[:i] if not g),default=None))
    return result


def public(book):
    drafts = book["attempts"]
    points = [(set(d["trace"]["passed"]),{r["id"] for r in d["trace"]["conditions"]
              if r["result"]=="unobserved"}) for d in drafts]
    result = progress(drafts,points,len(drafts[0]["trace"]["conditions"]))
    result["decisions"] = [dict(kind=n["kind"],**n["value"])
                           for n in ordered(Lineage(**book["trial_graph"]))
                           if n["kind"] in ("collection","unresolved")]
    return result


def score(order, drafts, tests):
    from study_movement153 import outcomes
    size = sum(map(len,tests.values()))
    points = []
    for d in drafts:
        hits = outcomes(order,d["text"],tests)
        points.append((hits,set()) if hits is not None else (set(),set(range(1,size+1))))
    return progress(drafts,points,size)


def run(folder, saved=None, exams=None):
    selection = decode(read(Path("records/e229/preservation.json")))["rows"]
    rows, grades = {}, {}
    for name,scan in sorted(selection.items()):
        if not scan.get("grafts"):
            continue
        era,mode,key = name.split("/")
        source = Path("records")/era
        order,book,calls = receipts(source,mode,key)
        if exams:
            from studio_evidence import snapshot
            pins = decode(read(source/"results.json"))["criteria"]
            tests = decode(snapshot(exams/era/"exam",pins)[key+".exam.json"])
            grades[name] = dict(alone=score(order,book["attempts"],tests))
        for style in ("collect","resume"):
            label = name.replace("/","-")+"-"+style
            slot = folder/label
            previous = saved[label] if saved is not None else decode(read(slot)) if slot.exists() else None
            if saved is not None or slot.exists():
                require(type(previous) is dict and type(previous["run"]["events"]) is list,"missing run")
            row,b = branch("base"+style+mode[-1],order,calls,previous["run"] if previous else None)
            charges = row["from_receipt"].count(None)
            require(charges<=int(style=="resume"),"unmatched calls")
            if style=="collect":
                require(scan["retained"]["product"]==digest(
                    b["current"].encode()),"replay result drift")
            result = dict(run=row,public=public(b))
            if previous is None:
                save_new(slot,encode(result))
                print(label,charges,len(b["attempts"]),flush=True)
            else:
                require(encode(result)==encode(previous),"branch drift")
            rows[label] = result
            if exams:
                grades[name][style] = score(order,b["attempts"],tests)
    require(saved is None or saved==rows,"coverage")
    return grades if exams else rows


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    path = Path(path)
    if action=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"branches.json",encode(run(path)))
    else:
        require(action in ("check","assess") and len(args)==int(action=="assess"),"input")
        prior = decode(read(path))
        require(type(prior) is dict,"missing trials")
        sys.stdout.buffer.write(encode(run(path.parent,prior,*map(Path,args))))
