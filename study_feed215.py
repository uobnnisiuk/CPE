"""Post-production diagnosis. No controller change, parameter invention or extra inference."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import blocks, branching, bridge, instruments, workshop
from cpe.studio.work import content
from study_coverage212 import ERAS
from study_outcome import receipts
from study_relations205 import material

ROOT = Path("records/e215")


def first(order,history):
    for d in history:
        if d["screen"]["verdict"]=="Pass":
            return dict(stop="already public")
        job = bridge.opportunity(order,d)
        if not job:
            continue
        source,name = job["provider"], job["target"]
        calls = d["trace"]["calls"]
        if name in branching.consequences(calls,[source]):
            continue
        parts = branching.files(d["text"],calls)
        require(d["units"]==parts,"source order")
        keep = blocks.keep_body(parts[name],name,parts)
        if not keep:
            continue
        helper,code = keep
        wrapper = code+f"def {name}(xs):\n    return {helper}({source}(xs))\n"
        proposal = content(workshop.combine(dict(d,units=parts),name,wrapper),order)
        check = instruments.incident(order,proposal)
        trace = branching.trace(order,check)
        after = branching.files(proposal,trace["calls"])
        if check["verdict"]=="Pass":
            require(after[source]==parts[source] and after[helper]==code
                    and set(trace["calls"][name]["uses"])=={source,helper},"unbound feed")
        return dict(stop=check["verdict"],draft=d["number"],provider=source,target=name,
                    before=d["text"],public_before=d["trace"]["passed"],text=proposal,
                    public_after=trace["passed"],checked=check["checked"])
    return dict(stop="no opportunity")


def samples():
    for era,total in {**ERAS,212:1,213:1}.items():
        for i in range(1,total+1):
            key = f"q{i}"
            for s in "ab":
                o,ds = material(era,key,s,None)
                yield f"e{era}-{key}-{s}",o,[d for d in ds if d["selected"]==d["number"]]
    large = decode(read(ROOT/"direct.json"))
    for key in ("q1","q2"):
        for arm in ("baseunita","baseunitb","largeunita"):
            o,b,_ = receipts(ROOT,"baseunit"+arm[-1],key)
            text = large[key]["call"]["product"] if arm.startswith("large") else b["first"]
            check = instruments.incident(o,text)
            trace = branching.trace(o,check)
            d = dict(number=1,text=text,screen=check,trace=trace,units=branching.files(text,trace["calls"]))
            yield "e215-"+key+"-"+arm,o,[d]


def collect():
    return {k:dict(order=version(order),**first(order,ds)) for k,order,ds in samples()}


def assess(rows,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    scores = {}
    for label,o,_ in samples():
        r = rows[label]
        if "text" not in r:
            continue
        era,key,_ = label.split("-")
        criteria = decode(read(Path("records")/era/"results.json"))["criteria"]
        cases = decode(snapshot(private/era/"exam",criteria)[key+".exam.json"])
        def score(text):
            hits = outcomes(o,text,cases)
            return None if hits is None else len(hits)
        scores[label] = dict(before=score(r["before"]),after=score(r["text"]),
                             total=sum(map(len,cases.values())))
    return scores


if __name__=="__main__":
    data = collect()
    if len(sys.argv)>1:
        require(data==decode(read(ROOT/"feed.json")),"different proposal")
        data = assess(data,Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(data))
