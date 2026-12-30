"""Re-evaluate previously sealed versions, not new attempts or changes to shipments."""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, construct, instruments, lab_worker, scoped
from cpe.studio.work import content
from study_coverage212 import ERAS
from study_relations205 import material, selected


def investigate(order,d):
    job = scoped.source(order,d)
    if not job or not next(scoped.coordinates(d["units"][job["provider"]]),None):
        return
    measurements = []
    def measure(text,name,xs):
        if len(measurements)>=12:
            return
        r = lab_worker.run({"product.py":text},name,xs)
        measurements.append(dict(source=version(text),name=name,xs=xs,ok=r["ok"],value=r.get("value")))
        return r.get("value") if r["ok"] else None
    info,edit = scoped.decide(order,d,job,measure)
    record = dict(base=d["number"],proposal=info,source=version(d["text"]),
                  prior=construct.frontier(order,d)[0],observations=measurements,variants={})
    if edit:
        # Repeat the fit from the exact source. All alternatives share the same measurements.
        by_input = {(r["source"],r["name"],tuple(r["xs"])):r["value"] for r in measurements}
        def replay(text,name,xs):
            return by_input[version(text),name,tuple(xs)]
        _,options = scoped.explore(job,d,replay)
        (_,body), = options
        for label,text in scoped.proposals(job,d,body,info["receiver"]):
            p = content(text,order)
            result = instruments.incident(order,p)
            record["variants"][label] = dict(text=p,public=branching.trace(order,result)["passed"])
        require(record["variants"][info["choice"]]["text"]==content(edit,order),"changed choice")
    return record


def collect():
    rows = {}
    for block in "ab":
        o,ds = material(218,"q1",block,None)
        for phase,d in [("first",ds[0]),("last",selected(ds))]:
            rows[block+"-"+phase] = investigate(o,d)
    earlier = {}
    for n,count in {**ERAS,212:1,213:1,215:2,216:1}.items():
        for i in range(count):
            for suffix in "ab":
                key = f"q{i+1}"
                order,ds = material(n,key,suffix,None)
                earlier[f"e{n}-{key}-{suffix}"] = dict(total=len(ds),selected=selected(ds)["number"],
                    solved=selected(ds)["screen"]["verdict"]=="Pass",
                    eligible=[x for d in ds if (x:=investigate(order,d))])
    require(sum(r["total"] for r in earlier.values())==243,"cohort changed")
    return dict(focus=rows,history=earlier)


def grade(data,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    result = {}
    for k,r in data["focus"].items():
        order,ds = material(218,"q1",k[0],None)
        exam = decode(snapshot(private/"e218"/"exam",
                      decode(read(Path("records/e218/results.json")))["criteria"])["q1.exam.json"])
        def score(source):
            ids = outcomes(order,source,exam)
            return len(ids) if ids is not None else None
        result[k] = dict(parent=score(ds[r["base"]-1]["text"]),
            variants={label:score(v["text"]) for label,v in r["variants"].items()})
    return result


if __name__=="__main__":
    rows = collect()
    if len(sys.argv)>1:
        require(encode(rows)==read(Path("records/e219/reuse.json")),"unbound experiment")
        rows = grade(rows,Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(rows))
