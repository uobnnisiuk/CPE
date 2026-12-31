"""Bounded contrasts for the public E231 ties. No oracle or decision change."""
from collections import Counter
from pathlib import Path
import sys

from cpe.generative.worker import exact
from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import linked_worker
from study_outcome import receipts

PIN = "cdbd5cdd2d9f62df5a140e81f179f5abca06e70e25d86d5e0c0659e8192abe4f"


def probes(order):
    public = [test["args"][0] for api in order["api"] for test in api["tests"]]
    seen = set(map(version,public))
    pool = []
    for width in range(1,9):
        for xs in public:
            for start in range(len(xs)-width+1):
                seq = xs[start:start+width]
                key = version(seq)
                if key not in seen:
                    seen.add(key)
                    pool.append(seq)
    if len(pool)<=8:
        return pool
    return [pool[i*(len(pool)-1)//7] for i in range(8)]


def observe(source, spec):
    a,b = [linked_worker.sample(source,spec) for _ in range(2)]
    if (type(a) is list and len(a)==len(spec["probes"]) and exact(a,b)
            and all(type(row) is dict and set(row)==set(spec["names"]) for row in a)):
        return a
    return None


def measure(order, drafts, pair):
    step,base = pair["step"],pair["base"]
    old,new = drafts[base-1],drafts[step-1]
    require(new["base"]==old["number"]==base and new["number"]==step and
            old["text"]!=new["text"], "historical pair drift")
    spec = dict(names=[a["name"] for a in order["api"]], probes=probes(order))
    item = dict(base=base,step=step,prior=version(old["text"]),proposal=version(new["text"]),
                probes=spec["probes"],executions=0,status="unobserved",differences=[])
    if not item["probes"]:
        return item
    left,right = [observe(d["text"],spec) for d in (old,new)]
    item["executions"] = 4
    if left is None or right is None:
        return item
    for xs,a,b in zip(item["probes"],left,right,strict=True):
        diff = {k:dict(prior=a[k],proposal=b[k]) for k in spec["names"] if not exact(a[k],b[k])}
        if diff:
            item["differences"].append(dict(xs=xs,outputs=diff))
    item["status"] = "difference" if item["differences"] else "no_difference_observed"
    return item


def study():
    raw = read(Path("records/e231/visibility.json"))
    require(digest(raw)==PIN,"different cohort")
    totals,rows,archives = Counter(difference=0,no_difference_observed=0,unobserved=0),{},{}
    for name,row in decode(raw)["rows"].items():
        pairs = [p for p in row["pairs"] if p["comparison"]["decision"]=="same"]
        if not pairs:
            continue
        era,mode,key = name.split("/")
        root = Path("records")/era
        archive = root/(mode+".zip")
        archives[str(archive)] = digest(read(archive))
        order,book,_ = receipts(root,mode,key)
        rows[name] = []
        for p in pairs:
            item = measure(order,book["attempts"],p)
            rows[name].append(item)
            totals[item["status"]] += 1
            totals.update(pairs=1,executions=item["executions"],probes=len(item["probes"]),
                          different_inputs=len(item["differences"]))
    require(totals["pairs"]==29,"incomplete cohort")
    return dict(visibility=PIN,archives=archives,totals=totals,rows=rows)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
