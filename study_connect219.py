"""Matched replay, retained consumer with earlier suppliers, and an alignment control."""
from pathlib import Path
import sys

from cpe.plant import encode, decode, read, require, version
from cpe.studio import blocks, scoped, workshop
from cpe.studio.work import content
from study_delay217 import replay
from study_reapply219 import investigate
from study_relations205 import material, selected
from study_salvage204 import screen

ROOT = Path("records/e219")


def align(o,d):
    job = scoped.source(o,d)
    if not job:
        return []
    name = job["provider"]
    old = d["units"][name]
    helper = blocks.keep_body(old,name,d["units"])
    if not helper:
        return []
    calc,body = helper
    options = []
    for (_,key),(a,action) in scoped.coordinates(old):
        shape = scoped.cuts(job["examples"],key,action)
        if not shape:
            continue
        default,boundary = shape
        code = (f"def {name}(xs):\n    part = {calc}(xs)\n    i = 0\n    out = []\n"
                f"    for x in xs:\n        if {a} == {boundary}:\n"
                "            if i >= len(part): return []\n"
                "            out.append(part[i])\n            i += 1\n"
                f"        else:\n            out.append({default})\n"
                "    if i != len(part): return []\n    return out\n")
        text = content(workshop.combine(d,name,body+"\n"+code),o)
        options.append(dict(field=a,condition=boundary,default=default,text=text,
                            public=screen(o,text,0)["trace"]["passed"]))
    return options


def history(block):
    o,ds = material(218,"q1",block,None)
    base = selected(ds)
    job = scoped.source(o,base)
    name = job["provider"]
    seen,results = set(),[]
    for donor in [base,*reversed(ds)]:
        digest = version(donor["units"][name])
        if digest in seen:
            continue
        seen.add(digest)
        start = screen(o,content(workshop.combine(base,name,donor["units"][name]),o),donor["number"])
        row = investigate(o,start)
        if not row:
            results.append(dict(donor=donor["number"],applied=False))
            continue
        results.append(dict(donor=donor["number"],applied=True,experiment=row))
        choice = row["proposal"]["choice"]
        if choice in row["variants"] and len(row["variants"][choice]["public"])==len(base["trace"]["conditions"]):
            break
    return results


def collect():
    o,_ = material(218,"q1","a",None)
    models = {}
    for label,r in decode(read(ROOT/"owners.json")).items():
        if "public" in r:
            d = screen(o,r["call"]["product"],1)
            models[label] = dict(align=align(o,d),scope=investigate(o,d))
    pairs = {}
    runs = decode(read(ROOT/"reuse.json"))["focus"]
    for block in "ab":
        run = replay(block,era="e218",style="reapply")
        variant = runs[block+"-first"]["variants"]["combined"]
        require(run["trials"][-1]["source"]==version(variant["text"]),"diverged")
        pairs[block] = dict(replay=run,history=history(block))
    return dict(models=models,paired=pairs)


def assess(data,private):
    from study_movement153 import outcomes
    from study_scope218 import LAP,BADGE,sample
    from studio_evidence import snapshot
    o,_ = material(218,"q1","a",None)
    exam = decode(snapshot(private/"e218"/"exam",
                  decode(read(Path("records/e218/results.json")))["criteria"])["q1.exam.json"])
    tests = {a["name"]:{tuple(t["args"][0]):t["expected"] for t in a["tests"]} for a in o["api"]}
    alphabet = sorted({x for xs in tests[LAP] for x in xs})
    contrasts = []
    for xs,bs in tests[BADGE].items():
        if not bs or len(xs)>=20 or len({x%10 for x in xs})!=1:
            continue
        laps = tests[LAP][xs]
        contrasts.extend((list(xs[:i])+[x]+list(xs[i:]),{LAP:laps[:i]+[0]+laps[i:],BADGE:bs})
                         for i in range(1,len(xs)) for x in alphabet if x%10!=xs[0]%10)
    require(len(contrasts)==72,"different contrast")
    result,cache = {},{}
    def grade(k,r):
        if r["text"] not in cache:
            hits = outcomes(o,r["text"],exam)
            score = dict(version=version(r["text"]),public=len(r["public"]),
                         independent=len(hits) if hits is not None else None)
            if score["public"]==8:
                measured = sample(r["text"],[xs for xs,_ in contrasts])
                score["preserved"] = sum(version(a)==version(b) for a,(_,b) in
                                         zip(measured,contrasts,strict=True))
            cache[r["text"]] = score
        result[k] = cache[r["text"]]
    def variants(k,r):
        if r:
            for label,v in r["variants"].items():
                grade(k+"-"+label,v)
    for label,r in data["models"].items():
        for i,a in enumerate(r["align"]):
            grade(label+"-align"+str(i),a)
        variants(label,r["scope"])
    for block,r in data["paired"].items():
        variants(block+"-first",decode(read(ROOT/"reuse.json"))["focus"][block+"-first"])
        for row in r["history"]:
            variants(block+"-"+str(row["donor"]),row.get("experiment"))
    return result


if __name__=="__main__":
    if len(sys.argv)==1:
        data = collect()
    else:
        data = assess(decode(read(ROOT/"connect.json")),Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(data))
