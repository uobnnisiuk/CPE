"""Known histories. All choices fixed from published logs before independent scoring."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, composition, construct, instruments, lab_worker, retention, workshop
from cpe.studio.work import content
from study_outcome import receipts


def record(order,d,*,test_behavior=False):
    pos = composition.direction(order,d)
    name = pos["provider"] if pos else (construct.frontier(order,d) or [None])[0]
    result = dict(base=version(d["text"]),unit=name,variants={})
    job = retention.opportunity(order,d,name)
    if not job:
        return result
    count = 0
    def measure(*args):
        nonlocal count
        count += 1
        return lab_worker.run(*args)
    evidence,body = retention.experiment(job,d,name,measure,**({"behavior":True} if test_behavior else {}))
    result.update(experiment=evidence,operations=count)
    def check(label,text):
        text = content(text,order)
        screen = instruments.incident(order,text)
        trace = branching.trace(order,screen)
        result["variants"][label] = dict(text=text,passed=trace["passed"],verdict=screen["verdict"])
        return dict(text=text,screen=screen,trace=trace,units=branching.files(text,trace["calls"]))
    def emit(label,draft):
        task = construct.frontier(order,draft)
        proposal = task and composition.confirmed(order,draft,task[0])
        if proposal:
            result[label] = proposal[0]
            check(label,workshop.combine(draft,task[0],proposal[1]))
    check("original",d["text"])
    emit("consumer",d)
    site = job[0]
    lines = d["units"][name].splitlines()
    lines.insert(site["end"],site["inner"]+site["state"]+" = "+str(site["initial"]))
    check("always",workshop.combine(d,name,"\n".join(lines)+"\n"))
    if body:
        draft = check("conditional",workshop.combine(d,name,body))
        if (set(draft["trace"]["passed"])>set(d["trace"]["passed"])
                and all(r["result"]=="passed" for r in draft["trace"]["conditions"] if r["name"]==name)):
            emit("installed",draft)
    return result


def collect(behavior):
    out = {}
    for era,key in (("e213","q1"),("e215","q1"),("e215","q2"),("e216","q1")):
        for block in "ab":
            o,book,_ = receipts(Path("records")/era,"baseunit"+block,key)
            out["-".join((era,key,block))] = dict(kept=book["attempts"][-1]["selected"],
                trials=[record(o,d,test_behavior=behavior) for d in book["attempts"]])
    return out


def score(data,private):
    from study_movement153 import outcomes
    from studio_evidence import snapshot
    scores = {}
    for k,row in data.items():
        era,key,block = k.split("-")
        root = Path("records")/era
        o,book,_ = receipts(root,"baseunit"+block,key)
        checks = snapshot(private/era/"exam",decode(read(root/"results.json"))["criteria"])
        cases = decode(checks[key+".exam.json"])
        def grade(text):
            ids = outcomes(o,text,cases)
            return len(ids) if ids is not None else None
        scores[k] = [{label:grade(v["text"]) for label,v in t["variants"].items()} for t in row["trials"]]
    return scores


if __name__=="__main__":
    kind,*extra = sys.argv[1:]
    require(kind in ("state","behavior"),"comparison")
    data = collect(kind=="behavior")
    if extra:
        require(encode(data)==read(Path("records/e217")/(kind+".json")),"unbound diagnostics")
        data = score(data,Path(extra[0]))
    sys.stdout.buffer.write(encode(data))
