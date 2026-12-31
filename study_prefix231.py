"""Retrospective scope checked against the original orders in docs/e231-prefix.md."""
from itertools import zip_longest
from pathlib import Path
import sys

from cpe.generative.worker import exact
from cpe.plant import decode, encode, read, require, version
from study_difference231 import observe
from study_outcome import receipts


def design(order):
    api = order["api"][0]
    short, extended = [], []
    seen = {version(t["args"][0]) for a in order["api"] for t in a["tests"]}
    for test in api["tests"]:
        xs,ys = test["args"][0],test["expected"]
        require(len(xs)==len(ys)<=20,"not per event")
        if xs:
            short.append(dict(xs=xs[:-1],prefix=ys[:-1]))
            extended.append(dict(xs=(xs+xs)[:20],prefix=ys))
    probes = []
    for pair in zip_longest(short,extended):
        for p in pair:
            if p and version(p["xs"]) not in seen:
                seen.add(version(p["xs"]))
                probes.append(p)
    return dict(name=api["name"],tests=probes[:8])


def plan():
    rows = decode(read(Path("records/e231/difference.json")))["rows"]
    result = {}
    for k in rows:
        era,mode,key = k.split("/")
        order = receipts(Path("records")/era,mode,key)[0]
        result[k] = None if (era,key)==("e202","q1") else design(order)
    return result


def measure(plans):
    contrasts = decode(read(Path("records/e231/difference.json")))["rows"]
    results = {}
    for k,p in plans.items():
        if not p:
            continue
        era,mode,key = k.split("/")
        order,book,_ = receipts(Path("records")/era,mode,key)
        spec = dict(names=[a["name"] for a in order["api"]],probes=[t["xs"] for t in p["tests"]])
        results[k] = []
        for pair in contrasts[k]:
            a,b = (book["attempts"][pair[j]-1]["text"] for j in ("base","step"))
            require((version(a),version(b))==(pair["prior"],pair["proposal"]),"product drift")
            left,right = [observe(s,spec) for s in (a,b)]
            data = None
            if left is not None and right is not None:
                data = []
                for t,x,y in zip(p["tests"],left,right,strict=True):
                    def holds(v):
                        return (type(v) is list and len(v)==len(t["xs"]) and
                                exact(v[:len(t["prefix"])],t["prefix"]))
                    old,new = x[p["name"]],y[p["name"]]
                    data.append(dict(prior=old,proposal=new,prior_holds=holds(old),
                                     proposal_holds=holds(new),changed=not exact(old,new)))
            results[k].append(dict(step=pair["step"],checks=data))
    return results


if __name__=="__main__":
    result = plan()
    if sys.argv[1:]:
        require(read(Path(sys.argv[1]))==encode(result),"test plan drift")
        result = measure(result)
    sys.stdout.buffer.write(encode(result))
