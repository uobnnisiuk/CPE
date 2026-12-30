"""Compare two unconditional proposals at exactly the previously eligible sites."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, composition, construct, instruments, retention, workshop
from cpe.studio.work import content
from study_relations205 import material

ROOT = Path("records/e217")


def apply(order,d,site,name):
    def check(body):
        source = content(body,order)
        screen = instruments.incident(order,source)
        view = branching.trace(order,screen)
        return dict(text=source,screen=screen,trace=view,units=branching.files(source,view["calls"]))
    def result(item):
        return dict(text=item["text"],passed=item["trace"]["passed"],verdict=item["screen"]["verdict"])

    options,viable = {},[]
    for guard in ("<",">"):
        code = retention.rewrite(d["units"][name],site,guard=guard)
        t = check(workshop.combine(d,name,code))
        options[guard] = result(t)
        if (set(t["trace"]["passed"])>set(d["trace"]["passed"])
                and all(r["result"]!="unobserved" and (r["name"]!=name or r["result"]=="passed")
                        for r in t["trace"]["conditions"])
                and t["units"].keys()==d["units"].keys()
                and all(t["units"][n]==d["units"][n] for n in t["units"] if n!=name)):
            viable.append((guard,t))
    selection = None
    if len(viable)==1:
        selection,t = viable[0]
        task = construct.frontier(order,t)
        op = task and composition.confirmed(order,t,task[0])
        if op:
            assembled = check(workshop.combine(t,task[0],op[1]))
            options["assembly"] = result(assembled)
    return dict(original=version(d["text"]),selected=selection,options=options)


def collect():
    rows = {}
    for key,history in decode(read(ROOT/"replay.json"))["history"].items():
        for i,r in enumerate(history):
            if type(r) is not dict:
                continue
            era,q,s = key.split("-")
            order,drafts = material(int(era[1:]),q,s,None)
            unit = r["report"]["unit"]
            site = next(retention.sites(drafts[i]["units"][unit]))
            require(site==r["report"]["site"],"changed site")
            rows[f"{key}-{i+1}"] = apply(order,drafts[i],site,unit)
    require(len(rows)==16,"incomplete controls")
    return rows


def score(rows,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    report = {}
    for key,row in rows.items():
        era,q,s,n = key.split("-")
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        cases = decode(snapshot(private/era/"exam",pins)[q+".exam.json"])
        order,drafts = material(int(era[1:]),q,s,None)
        def grade(code):
            ids = outcomes(order,code,cases)
            return len(ids) if ids is not None else None
        report[key] = dict(original=grade(drafts[int(n)-1]["text"]),
                           changed={k:grade(x["text"]) for k,x in row["options"].items()})
    return report


if __name__=="__main__":
    rows = collect()
    if len(sys.argv)>1:
        require(encode(rows)==read(ROOT/"bounds.json"),"unbound proposals")
        rows = score(rows,Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(rows))
