"""Researcher-assisted, after the known replay only. No dispatch or change to production."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import mapchain,salvage,workshop
from study_outcome import receipts
from study_recovery230 import evaluate


POSTER = ("""def finish_times(xs):
    elapsed = 0
    left = 0
    result = []
    for i in range(len(xs)):
        if i == 0 or xs[i] != xs[i-1]:
            elapsed += 3 if i == 0 else 5
            left = 4
        elif left == 0:
            elapsed += 2
            left = 4
        elapsed += 1
        left -= 1
        result.append(elapsed)
    return result
""","""def poster_minutes(xs):
    ends = finish_times(xs)
    result = []
    last = 0
    for end in ends:
        result.append(end - last)
        last = end
    return result
""")

SLIDES = ("""def slide_starts(xs):
    positions = []
    start = 0
    used = 0
    for i in range(len(xs)):
        positions.append(start)
        if i + 1 < len(xs):
            used = min(3, xs[i] - used - 1, xs[i+1] - 1)
            start += xs[i] - used
    return positions
""","""def solo_times(xs):
    starts = slide_starts(xs)
    result = []
    for i in range(len(xs)):
        begin = starts[i]
        end = starts[i] + xs[i]
        if i > 0:
            begin = max(begin, starts[i-1] + xs[i-1])
        if i + 1 < len(xs):
            end = min(end, starts[i+1])
        result.append(end - begin)
    return result
""")


def relation(job):
    """Actual collisions. Absence of a collision is inconclusive."""
    known = {k:[] for k in ("now","with_input","with_previous","with_neighbors")}
    needed = []
    for r in job["examples"]:
        values,xs = r["history"],r["xs"]
        for i,val in enumerate(values):
            prev = [values[i-1],xs[i-1]] if i>0 else []
            nxt = values[i+1:i+2]
            known["now"].append(val)
            known["with_input"].append([val,xs[i]])
            known["with_previous"].append([val,xs[i],prev])
            known["with_neighbors"].append([val,xs[i],prev,nxt])
        needed.extend(r["needed"])
    return {k:mapchain.conflict(v,needed) for k,v in known.items()}


def study():
    cohort = decode(read(Path("records/e237/known.json")))["rows"]
    public,material = {},{}
    for name,row in cohort.items():
        if not any(len(o.get("directions",[]))==2 and all(
                d["consumer"]["state"]=="conflict" for d in o["directions"])
                for o in row["arms"]["composemap"]["opportunities"]):
            continue
        era,mode,key = name.split("/")
        order,book,_ = receipts(Path("records")/era,mode,key)
        h = book["attempts"]
        base = h[h[-1]["selected"]-1]
        require(salvage.observed(base) and book["current"]==base["text"],"wrong base")
        a,b = {"e196":POSTER,"e215":SLIDES}[era]
        p,q = [s.split("(")[0][4:] for s in (a,b)]
        jobs = mapchain.aligned(order)
        job, = [j for j in jobs if j["provider"]==p and j["target"]==q]
        conditions = {}
        sources = {}
        for label,src in (("base",base["text"]),("upstream",workshop.combine(base,p,a)),
                          ("downstream",workshop.combine(base,q,b)),("both",a+"\n"+b)):
            d = evaluate(order,src)
            require(salvage.observed(d),"incomplete observation")
            conditions[label] = dict(product=version(d["text"]),public=d["trace"]["passed"],
                                     dependencies={k:v["uses"] for k,v in d["trace"]["calls"].items()})
            sources[label] = d["text"]
        public[name] = dict(step=base["number"],provider=p,target=q,collisions=relation(job),
                            conditions=conditions)
        material[name] = order,sources
    require(len(material)==3,"changed failure population")
    return public,material


def score(material,root):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    scores = {}
    for name,(order,sources) in material.items():
        era,_,key = name.split("/")
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        tests = decode(snapshot(root/era/"exam",pins)[key+".exam.json"])
        sets = {k:outcomes(order,s,tests) for k,s in sources.items()}
        require(all(v is not None for v in sets.values()),"unobserved variant")
        sides = {}
        low = 1
        for api in order["api"]:
            unit = api["name"]
            high = low+len(tests[unit])
            sides[unit] = set(range(low,high))
            low = high
        base = sets["base"]
        scores[name] = dict(total=low-1,
            conditions={k:dict(passed=len(v),gain=len(v-base),loss=len(base-v),
                        by_unit={n:len(ids&v) for n,ids in sides.items()}) for k,v in sets.items()},
            both_required=len(sets["both"]-sets["upstream"]-sets["downstream"]-base))
    return scores


if __name__=="__main__":
    report,material = study()
    if sys.argv[1:]:
        pin,root = map(Path,sys.argv[1:])
        require(read(pin)==encode(report),"unfrozen counterfactual")
        report = score(material,root)
    sys.stdout.buffer.write(encode(report))
