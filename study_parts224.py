"""Post-seal use of parts. Eligibility and full assembly are replayed before any exam is read."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, instruments
from cpe.studio.lineage import Lineage
from study_outcome import receipts
from study_workshop import ordered


def measure(order, source):
    result = instruments.incident(order,source)
    trace = branching.trace(order,result)
    return dict(product=version(source),passed=trace["passed"],checked=result["checked"],
                verdict=result["verdict"])


def extract(order,book,calls,mode,subjects):
    if not book:
        return None
    graph = Lineage(**book["trial_graph"])
    graph.check()
    events = [n for n in ordered(graph) if n["kind"]=="piece-result"]
    commands = [c for c in calls if c["node"] in ("piece","properties") and c["state"]=="ok"]
    units = {}
    for entry,call in zip(events,commands,strict=True):
        r = entry["value"]
        name = r["target"]
        origin = graph.get(r["source"])
        source = origin["value"]["source"]
        msg = call["message"]
        require(name not in units and origin["kind"]=="piece-source" and
                origin["value"]["target"]==name and origin["value"]["kind"]==r["kind"] and
                source==msg["start"]+call["response"]["text"],"unbound component")
        single = dict(order,api=[a for a in order["api"] if a["name"]==name])
        result = measure(single,source)
        # Exact text of a definition, ignoring only surrounding whitespace.
        present = [d["number"] for d in book["attempts"] if
                   d["units"].get(name,"").strip()==source.strip()]
        key = mode+"/"+name
        subjects[key] = single,source
        units[name] = dict(seed=call["seed"],kind=r["kind"],calibration=r["outcome"],
            checked=r["checked"],trials=present,retained=book["attempts"][-1]["selected"] in present,
            standalone=result)
    return units


def collect(root):
    subjects,parts = {},{}
    for mode in decode(read(root/"campaign.json"))["modes"]:
        order,book,calls = receipts(root,mode,"q1")
        parts[mode] = extract(order,book,calls,mode,subjects)
    pairs,joins = [],[]
    for block in "ab":
        for supply in ("","prep"):
            direct,ref = ["base"+style+supply+block for style in ("part","oracle")]
            if direct not in parts and ref not in parts:
                continue
            a,b = parts[direct] or {},parts[ref] or {}
            for name in sorted(a.keys() & b.keys()):
                if a[name]["seed"]==b[name]["seed"]:
                    pairs.append(dict(direct=direct,reference=ref,target=name,
                        same=a[name]["standalone"]["product"]==b[name]["standalone"]["product"],
                        outcomes=[r[name]["calibration"] for r in (a,b)]))
            names = [x["name"] for x in order["api"]]
            for modes in ((direct,ref),(ref,direct)):
                keys = [mode+"/"+name for mode,name in zip(modes,names,strict=True)
                        if (parts[mode] or {}).get(name,{}).get("calibration")=="consistent"]
                if len(keys)==2:
                    text = "\n".join(subjects[k][1] for k in keys)
                    key = "join/"+str(len(joins))
                    joins.append(dict(id=key,parts=keys,public=measure(order,text)))
                    subjects[key] = order,text
    return dict(parts=parts,pairs=pairs,joins=joins),subjects


def assess(root,exam,subjects):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    cases = decode(snapshot(exam,decode(read(root/"results.json"))["criteria"])["q1.exam.json"])
    scores = {}
    for key,(order,source) in subjects.items():
        hits = outcomes(order,source,cases)
        scores[key] = dict(product=version(source),independent=None if hits is None else len(hits),
                           total=sum(len(cases[a["name"]]) for a in order["api"]))
    return scores


if __name__=="__main__":
    root,*args = map(Path,sys.argv[1:])
    result,subjects = collect(root)
    if args:
        require(encode(result)==read(root/"parts.json"),"changed selection")
        result = assess(root,args[0],subjects)
    sys.stdout.buffer.write(encode(result))
