"""Historical E168 only. Disable individual rules in the archived second attempts.

No new repair is added. Check outputs on public frames and alternate inputs,
without feeding hand-aligned diagnostics to either production arm.
"""
from itertools import product
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require
from cpe.studio.linked_worker import sample
from study_outcome import receipts
from study_parts168 import align


def source_pair(key):
    root = Path("records/e168")
    archives = decode(read(root/"results.json"))["archives"]
    endpoints = []
    for mode,pin in archives.items():
        require(digest(read(root/(mode+".zip")))==pin, "archive drift")
        order, data, _ = receipts(root,mode,key)
        a,b = data["attempts"][:2]
        require(b["base"]==1 and b["selected"]==1, "not rejected")
        endpoints.append((order,a["text"],b["text"]))
    require(len(endpoints)==2 and endpoints[0]==endpoints[1],"inconsistent initial pair")
    return endpoints[0]


def series(order, text, xs):
    names = [a["name"] for a in order["api"]]
    for start in range(0,len(xs),8):
        batch = xs[start:start+8]
        spec = dict(names=names,probes=batch)
        r = sample(text,spec)
        require(r is not None and r==sample(text,spec) and len(r)==len(batch),"unobserved")
        yield from r


def changes(order, old, new):
    rows = [(a["name"],t) for a in order["api"] for t in a["tests"]]
    args = [t["args"][0] for name,t in rows]
    state = []
    for text in (old,new):
        scores = set()
        for i,((name,t),xs,res) in enumerate(zip(rows,args,series(order,text,args),strict=True),1):
            y = align(name,xs,t["expected"])
            z = align(name,xs,res[name])
            require(y is not None and z is not None, "unpaired")
            scores.update((i,j) for j,(a,b) in enumerate(zip(y,z,strict=True),1) if a==b)
        state.append(scores)
    a,b = state
    return dict(gained=sorted(b-a),lost=sorted(a-b),kept=len(a & b))


def without(text, start, end, prefix=""):
    require(text.count(start)==1, "ambiguous rule")
    a,b = text.split(start)
    require(b.count(end)==1,"ambiguous continuation")
    return a+prefix+end+b.split(end)[1]


def angles():
    order,a,b = source_pair("r1")
    rows = [list(range(i,i+20)) for i in range(0,360,20)]
    report = {}
    for tie,wrap in product((True,False),repeat=2):
        text = b
        if not tie:
            text = without(text,"        if abs(angle - nearest)", "        # Ensure")
        if not wrap:
            text = without(text,"        if nearest < 0:", "        result.append(nearest)")
        report[f"tie{int(tie)}_wrap{int(wrap)}"] = text
    results = {}
    for name, text in dict(base=a,**report).items():
        missed = {k["name"]:[] for k in order["api"]}
        for xs,out in zip(rows,series(order,text,rows),strict=True):
            for x,mark,turn in zip(xs,out["snapped_angles"],out["turn_amounts"],strict=True):
                # Nearest mark by signed circular distance, clockwise wins ties.
                delta = min(range(-x,360-x,30),key=lambda d:(min(abs(d),360-abs(d)),d%360))
                if (x+delta)%360!=mark:
                    missed["snapped_angles"].append(x)
                if (delta+180)%360-180!=turn:
                    missed["turn_amounts"].append(x)
        results[name] = dict(source=digest(text.encode()),incorrect_degrees=missed,
                             public=changes(order,a,text))
    return results


def frames():
    order,a,b = source_pair("r2")
    no_previous = without(b,"        if prev_reading is not None and abs(reading",
                          " abs(reading - current_display)", "        if")
    no_display_update = b.replace("            current_display = reading","            pass")
    xs = [[7,7],[7,-1,7],[2,4],[2,2],[0,-1,0],[7,10,9,7,4,5]]
    rows = {}
    for name,text in (("base",a),("proposal",b),("no_previous",no_previous),
                      ("no_display_update",no_display_update)):
        outputs = list(series(order,text,xs))
        rows[name] = dict(source=digest(text.encode()),public=changes(order,a,text),outputs=outputs)
    return dict(inputs=xs,versions=rows)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(dict(angles=angles(),frames=frames())))
