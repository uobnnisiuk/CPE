"""Operate on all 20 previous unit orders. Keep the same original calls and their order."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from study_relations205 import ORDERS, material, search, selected, solved
from study_bridge208 import inspect

PRIOR = {**ORDERS,205:3,206:2}


def plans():
    rows = {}
    for era,n in PRIOR.items():
        for i in range(1,n+1):
            key = f"q{i}"
            for suffix in ("a","b"):
                label = f"e{era}-{key}-{suffix}"
                order,drafts = material(era,key,suffix,None)
                if not drafts:
                    rows[label] = None
                    continue
                cache = {}
                initial = selected(drafts)
                left = search(order,drafts,cache,weave=True)
                right = search(order,drafts,cache,bridge=True)
                rows[label] = dict(solved=solved(drafts),supply=[inspect(order,d) for d in drafts],
                    plain=left,bridge=right,order=version(order),
                    products={version(t):t for t in [initial["text"],*cache]})
    return rows


def assess(path,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    rows = decode(read(path))
    require(rows==plans(),"changed plans")
    scores = {}
    for label,row in rows.items():
        if not row:
            scores[label] = None
            continue
        era,key,_ = label.split("-")
        order = decode(read(Path("examples")/era/(key+".json")))
        bank = snapshot(private/era/"exam",decode(read(Path("records")/era/"results.json"))["criteria"])
        tests = decode(bank[key+".exam.json"])
        hits = {k:outcomes(order,t,tests) for k,t in row["products"].items()}
        def support(item):
            passed = hits[item["source"]]
            return len(passed) if passed is not None else None
        result = scores[label] = dict(total=sum(map(len,tests.values())),start=support(row["bridge"]["start"]))
        for arm in ("plain","bridge"):
            info = row[arm]
            result[arm] = dict(end=support(info["final"]),
                trials=[dict(kind=d["plan"]["edit"]["kind"],kept=d["kept"],hits=support(d["outcome"]))
                        for d in info["checks"]])
    return scores


if __name__=="__main__":
    sys.stdout.buffer.write(encode(assess(*map(Path,sys.argv[1:])) if sys.argv[1:] else plans()))
