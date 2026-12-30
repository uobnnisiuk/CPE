"""Retrospective only. Do not alter the release, trial budget or eligibility.

Rebuild the API-reachable submodule only after the isolated allowlist has
accepted the definitions and rejected the final reachability check. Run the
unchanged judge again. Never execute a candidate in the research process.
"""
import ast
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require
from cpe.studio import branching, interventions, linked_worker
from studio_evidence import snapshot
from study_movement153 import outcomes
from study_outcome import receipts


def trim(order, draft):
    source = draft["text"]
    funcs = [dict(name=a["name"],args=["xs"],uses=[],tests=a["tests"]) for a in order["api"]]
    rejected = linked_worker.inspect(source,funcs,observe=True)
    require(rejected["errors"]==["ValueError unused helper"] and rejected["checked"]==0,
            "must first pass isolated syntax and dependency checks")
    tree = ast.parse(source)
    names = {f.name for f in tree.body}
    layout = {}
    for f in tree.body:
        uses = {c.func.id for c in ast.walk(f) if isinstance(c,ast.Call)
                and isinstance(c.func,ast.Name) and c.func.id in names}
        layout[f.name] = dict(start=f.lineno,end=f.end_lineno,uses=sorted(uses))
    base = dict(units=branching.files(source,layout),trace=dict(calls=layout))
    revised = interventions.transfer(order,base,base,[])
    report = linked_worker.inspect(revised,funcs,observe=True)
    kept = report.get("layout",{})
    require(kept and set(kept)<names and
            all(v==base["units"][k] for k,v in branching.files(revised,kept).items()),
            "retained definitions changed")
    return revised,dict(original=digest(source.encode()),candidate=digest(revised.encode()),
                        removed=sorted(names-set(kept)),public=branching.trace(order,report)["passed"])


def study(root,exam=None,*,first_only=False):
    releases = decode(read(root/"results.json"))
    runs, sources = {}, {}
    seen = set()
    for mode, orders in releases["arms"].items():
        if first_only and mode.startswith(("mid","large")):
            continue
        for key, outcome in orders.items():
            order,data,_ = receipts(root,mode,key)
            if not data:
                continue
            for draft in data["attempts"][:1] if first_only else data["attempts"]:
                if first_only:
                    pin = (key,digest(draft["text"].encode()))
                    if pin in seen:
                        continue
                    seen.add(pin)
                if draft["screen"]["errors"]!=["ValueError unused helper"]:
                    continue
                source, record = trim(order,draft)
                number = str(draft["number"])
                require(record["original"]==outcome["grades"]["trial"+number]["product"],
                        "ungraded source")
                name = "-".join([mode,key,number])
                runs[name] = record
                sources[name] = order,key,source
    if exam:
        bank = snapshot(exam,releases["criteria"])
        for name,(order,key,source) in sources.items():
            passed = outcomes(order,source,decode(bank[key+".exam.json"]))
            runs[name]["independent"] = len(passed) if passed is not None else None
    return dict(distinct_first=len(seen),rejected=runs) if first_only else runs


if __name__=="__main__":
    root = Path(sys.argv[1])
    exam = Path(sys.argv[2]) if len(sys.argv)==3 else None
    if root.name in ("e193","e222"):
        result = study(root,exam)
    else:
        require(root.name=="records","invalid archive")
        # Earlier software cohorts with movement measurements. One distinct
        # first draft per order and content. No replay of an improved history.
        result = {}
        for n in (148,153,155,158,160,162,163,165,166,168,169,170,172,174,176,190):
            era = f"e{n}"
            result[era] = study(root/era,exam/era/"exam" if exam else None,first_only=True)
    sys.stdout.buffer.write(encode(result))
