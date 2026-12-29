"""Matched one-call experiment on prior unit runs. No independent results until fixed."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import bridge, branching, workshop
from cpe.studio.work import content
from study_relations205 import material, selected
from study_outcome import receipts
from cross_e108 import trial

CASES = {203:2,205:3,206:2}


def eligible():
    for era,n in CASES.items():
        for i in range(1,n+1):
            key = f"q{i}"
            for s in ("a","b"):
                order,book = material(era,key,s,None)
                label = f"e{era}-{key}-{s}"
                _,_,calls = receipts(Path(f"records/e{era}"),"baseunit"+s,key)
                for j in range(1,len(book)):
                    d = selected(book[:j])
                    job = bridge.opportunity(order,d)
                    if job and bridge.prompt(order,job):
                        require(book[j]["base"]==d["number"] and calls[j]["node"]=="retry",
                                "not the same starting point")
                        yield label,order,d,job,calls[j],book[j]
                        break
                else:
                    yield label,order,None,None,None,None


def run(root,archive=None):
    results = {}
    for label,order,d,job,call,prior in eligible():
        if not job:
            results[label] = None
            continue
        path = root/label
        past = archive[label]["call"] if archive is not None else decode(read(path)) if path.exists() else None
        def apply(reply):
            body = bridge.assemble(job,reply)
            if not body:
                return ""
            return content(workshop.combine(d,job["target"],body),order)
        msg = bridge.prompt(order,job)
        row = trial(encode(order),label,(msg,call["seed"]),past,arm="baseunit",maximum=360,
                    assemble=apply,record_unusable=True)
        if past is None:
            save_new(path,encode(row))
            print(label,row["input"],row["output"],flush=True)
        trace = branching.trace(order,row["public"])
        results[label] = dict(base=d["number"],before=version(d["text"]),job=job,
            prior=prior["number"],target=prior["plan"]["target"],control=version(prior["text"]),
            original=prior["trace"]["passed"],actual=trace["passed"],call=row)
    require(archive is None or results==archive,"receipt drift")
    return results


def assess(rows,private):
    from study_movement153 import outcomes
    from studio_evidence import snapshot
    result = {}
    for label,order,d,job,call,prior in eligible():
        if job:
            era,key,_ = label.split("-")
            bank = snapshot(private/era/"exam",decode(read(Path("records")/era/"results.json"))["criteria"])
            tests = decode(bank[key+".exam.json"])
            def hits(text):
                ids = outcomes(order,text,tests)
                return None if ids is None else len(ids)
            result[label] = dict(total=sum(map(len,tests.values())),held=hits(d["text"]),
                ordinary=hits(prior["text"]),projection=hits(rows[label]["call"]["product"]))
    return result


if __name__=="__main__":
    op,location,*args = sys.argv[1:]
    path = Path(location)
    if op=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"sessions.json",encode(run(path)))
    else:
        require(op in ("check","assess"),"mode")
        results = run(path.parent,decode(read(path)))
        if op=="assess":
            results = assess(results,Path(args[0]))
        sys.stdout.buffer.write(encode(results))
