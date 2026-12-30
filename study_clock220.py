"""After the prospective runs. Researcher supplies the idle value and the clock hypothesis."""
import ast
from pathlib import Path
import sys

from cpe.plant import encode,decode,read,require,version
from cpe.studio import bridge,composition,lab_worker,workshop
from cpe.studio.work import content
from study_relations205 import material
from study_salvage204 import screen


def clock(body,expression="max(tick - 1, 0)"):
    # Keep existing state, actions and report untouched. Recognize only a single
    # literal vector in a simple loop. This intervention is not a production rule.
    root = ast.parse(body).body[0]
    vectors = [n.targets[0].id for n in root.body if isinstance(n,ast.Assign)
               and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)
               and isinstance(n.value,ast.List) and len(n.value.elts)>=2
               and all(isinstance(e,ast.Constant) and e.value==0 for e in n.value.elts)]
    loops = [n for n in root.body if isinstance(n,ast.For)]
    if len(vectors)!=1 or len(loops)!=1 or any(isinstance(n,ast.Name) and n.id=="tick" for n in ast.walk(root)):
        return
    var, = vectors
    loop, = loops
    tick = ast.parse(f"{var} = [({expression}) for tick in {var}]").body[0]
    loop.body.insert(0,tick)
    yield "before",ast.unparse(root)
    loop.body.append(loop.body.pop(0))
    yield "after",ast.unparse(root)


def project(job,d):
    name = job["provider"]
    cache = {}
    def run(xs):
        key = tuple(xs)
        if key not in cache:
            r = lab_worker.run({"product.py":d["text"]},name,xs)
            v = r.get("value")
            cache[key] = v if r["ok"] and type(v) is list and len(v)==len(xs) else None
        return cache[key]
    def assemble(xs,idle):
        result = [0]*len(xs)
        for who in sorted({abs(x) for x in xs}-{0}):
            indices = [i for i,x in enumerate(xs) if abs(x)==who]
            if idle:
                part = run([x if abs(x)==who else 0 for x in xs])
                if part is None:
                    return
                result = [a+b for a,b in zip(result,part,strict=True)]
            else:
                part = run([xs[i] for i in indices])
                if part is None:
                    return
                for i,v in zip(indices,part,strict=True):
                    result[i] = v
        return result
    rows = []
    for r in job["examples"]:
        xs = r["xs"]
        all_at_once = run(xs)
        compressed,idle = assemble(xs,False),assemble(xs,True)
        rows.append(dict(xs=xs,original=all_at_once,compressed=compressed,same_clock=idle,
                         agreement=idle is not None and idle==all_at_once,
                         passing=[label for label,out in (("compressed",compressed),("same_clock",idle),
                                 ("original",all_at_once)) if out==r["history"]]))
    return dict(rows=rows,operations=len(cache))


def extended(job):
    # Reuse consecutive-run construction. Try each observed constant rather
    # than telling it the number of resources or the index convention.
    results = []
    for k in sorted({v for e in job["examples"] for v in e["history"]}):
        for edge in ("first","last"):
            for column in ("i","i+1"):
                for row in job["examples"]:
                    history = row["history"]
                    delta = 1 if edge=="last" else -1
                    found = [i+int(column=="i+1") for i,v in enumerate(history)
                             if v==k and (not 0<=i+delta<len(history) or history[i+delta]!=v)]
                    if found!=row["needed"]:
                        break
                else:
                    results.append(dict(kind="interval",guard=f"now == {k}",bounds=edge,column=column))
    return results


def collect():
    o,_ = material(220,"q1","a",None)
    name,target = [a["name"] for a in o["api"]]
    job = bridge.aligned(o,name,target)
    raw = dict(job,examples=[dict(r,history=r["xs"]) for r in job["examples"]])
    options = extended(job)
    original = composition.matches(job,cross_check=True)
    result = dict(original=original,extended=options,raw=extended(raw),trials={})
    cache = {}
    for block in "ab":
        _,ds = material(220,"q1",block,None)
        for d in ds:
            code = d["text"]
            digest = version(code)
            key = block+str(d["number"])
            if digest in cache:
                result["trials"][key] = dict(repeat=cache[digest])
                continue
            cache[digest] = key
            row = dict(source=digest,projection=project(job,d),changes={})
            result["trials"][key] = row
            for when,body in clock(d["units"][name]):
                text = content(workshop.combine(d,name,body),o)
                parent = screen(o,text,1)
                passed = parent["trace"]["passed"]
                entry = row["changes"][when] = dict(text=text,public=passed)
                if not parent["units"] or not set(passed)>set(d["trace"]["passed"]):
                    continue
                if any(t["name"]==name and t["result"]!="passed" for t in parent["trace"]["conditions"]):
                    continue
                if not original and len(options)==1 and not result["raw"]:
                    new = composition.render(job,options[0])
                    combined = content(workshop.combine(parent,target,new),o)
                    trial = screen(o,combined,2)
                    entry["combined"] = dict(text=combined,public=trial["trace"]["passed"])
    return result


def grade(private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    root = Path("records/e220")
    o,_ = material(220,"q1","a",None)
    exam = decode(snapshot(private/"e220"/"exam",decode(read(root/"results.json"))["criteria"])["q1.exam.json"])
    rows = {}
    for key,d in decode(read(root/"clock.json"))["trials"].items():
        for when,c in d.get("changes",{}).items():
            for label,r in ((when,c),(when+"-combined",c.get("combined"))):
                if r:
                    hits = outcomes(o,r["text"],exam)
                    rows[key+"-"+label] = dict(version=version(r["text"]),
                                               hits=len(hits) if hits is not None else None)
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(collect() if len(sys.argv)==1 else grade(Path(sys.argv[1]))))
