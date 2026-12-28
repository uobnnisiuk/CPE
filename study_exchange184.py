"""After unsealing: cross each measured checker with both generated domains.
The batch caller knows only the campaign, never a solution from independent QA.
"""
from itertools import product
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import lab_worker
from studio_evidence import snapshot
from study_outcome import receipts
from study_workshop import Lineage, ordered

ROOT = Path("records/e184")


def inputs(key,seed):
    order,material,calls = receipts(ROOT,"basereuse"+seed,key)
    graph = Lineage(**material["trial_graph"])
    graph.check()
    nodes = list(ordered(graph))
    files, = [n["value"]["files"] for n in nodes if n["kind"]=="use-test"]
    axes, = [n["value"]["grid"] for n in nodes if n["kind"]=="search-input"
             and n["value"]["method"]=="domains"]
    result = [n["value"]["result"] for n in nodes if n["kind"]=="reuse-result"][-1]
    _,_,other = receipts(ROOT,"basescope"+seed,key)
    def prefix(rows):
        return [(x["node"],x["seed"],x["message"],x["response"]["text"]) for x in rows[:4]]
    return order["fields"],files,axes,result["value"],prefix(calls)==prefix(other)


def measure(files,axes):
    require(lab_worker.bounded(axes) and len(axes)==3,"unexpected grid")
    products = list(product(*axes))
    rows = []
    for i in range(0,len(products),60):
        chunk = products[i:i+60]
        caller = ("def batch(xs):\n    output = []\n    for point in "+
                  repr([list(t) for t in chunk])+":\n        output.append(probe(point))\n    return output\n")
        result = lab_worker.run(dict(files,**{"batch.py":caller}),"batch",[],trace=False)
        require(result["ok"] and all(type(x) is bool for x in result["value"]),"batch unavailable")
        rows.extend(zip(chunk,result["value"],strict=True))
    return rows


def study(private):
    report = {}
    for key in ("l1","l2"):
        samples = {s:inputs(key,s) for s in "ab"}
        report[key] = {}
        for seed,(fields,files,grid,saved,paired) in samples.items():
            runs = {}
            for second,(_,_,axes,_,_) in samples.items():
                if version(axes) not in runs:
                    runs[version(axes)] = measure(files,axes)
                rows = runs[version(axes)]
                positive = [xs for xs,flag in rows if flag]
                if seed==second:
                    require(saved["matched"]==len(positive) and saved["visited"]==len(rows)
                            and saved["first"]==(list(positive[0]) if positive else None),
                            "batch drift")
                stat = dict(scope_same_first_four=paired,checker=version(files),grid=version(axes),
                            n=len(rows),matched=len(positive))
                if private:
                    tests = snapshot(private,decode(read(ROOT/"results.json"))["criteria"])
                    accepted = {tuple(row[k] for k in fields) for row in decode(tests[key+".exam.json"])}
                    stat.update(false_positive=len(set(positive)-accepted),
                                false_negative=sum(not flag and xs in accepted for xs,flag in rows),
                                outside=len(accepted-{xs for xs,_ in rows}),
                                first=positive[0] in accepted if positive else None,
                                reverse=positive[-1] in accepted if positive else None)
                report[key][seed+second] = stat
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]) if len(sys.argv)>1 else None)))
