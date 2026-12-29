"""Known-order stress test. A parent implementation is a predictor, not an oracle."""
from collections import Counter
from itertools import batched, islice
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import linked_worker
from cross_expect214 import inputs, prompt
from study_witness211 import probes


def decision(rows,calibrated,pair,prior):
    agree = {r["support"] for r in rows}
    if calibrated and len(agree)==1 and None not in agree:
        i, = agree
        return dict(kept=version(pair[i]),withdrawn=version(pair[1-i]))
    return dict(kept=version(prior),withdrawn=None)


def stress(order,target,pair,prior,sample):
    provider, = [a["name"] for a in order["api"] if a["name"]!=target]
    tests = next(a["tests"] for a in order["api"] if a["name"]==target)
    examples = [dict(xs=t["args"][0]) for t in tests]
    all_values = list(dict.fromkeys(x for r in examples for x in r["xs"]))
    alphabets = [all_values[:2],sorted(all_values)[:2],sorted(all_values,key=lambda x:(abs(x),-x))[:2]]
    points = list(dict.fromkeys(tuple(xs) for alphabet in alphabets
                               for xs in islice(probes(dict(examples=examples),alphabet),128)))
    def observe(source,inputs):
        batch = linked_worker.sample(source,dict(names=[provider,target],probes=inputs))
        require(batch and len(batch)==len(inputs),"incomplete observations")
        return batch

    point = sample["xs"]
    calibration = min((t["args"][0] for t in tests if t["args"][0]!=point),
                      key=lambda x:abs(len(x)-len(point)))
    _,expected = prompt(order,target,point)
    observed = observe(prior,[calibration])[0][target]
    valid = observed==expected
    rows = []
    batches = 0
    for group in batched(points,8):
        xs = list(map(list,group))
        a,b = [observe(text,xs) for text in pair]
        batches += 2
        tests = []
        for x,l,r in zip(xs,a,b,strict=True):
            require(l[provider]==r[provider],"different suppliers")
            if l[target]!=r[target]:
                tests.append((x,l[provider],[l[target],r[target]]))
        if not tests:
            continue
        forecasts = observe(prior,[x for x,_,_ in tests])
        batches += 1
        for (x,history,options),prediction in zip(tests,forecasts,strict=True):
            require(prediction[provider]==history,"changed supplier")
            value = prediction[target]
            rows.append(dict(xs=x,history=history,options=options,prediction=value,
                             support=options.index(value) if value in options else None))
    seed, = [r for r in rows if r["xs"]==point]
    require(seed["options"]==[sample[target][k] for k in "AB"],"wrong pair")
    examples = {}
    counts = Counter()
    for r in rows:
        category = str(r["support"])
        counts[category]+=1
        examples.setdefault(category,r)
    return dict(alphabets=alphabets,probes=len(points),batches=batches+1,
                calibration=dict(xs=calibration,expected=expected,actual=observed),
                candidates=list(map(version,pair)),prior=version(prior),first=seed,
                differences=len(rows),counts=dict(counts),examples=examples,observations=version(rows),
                single=decision([seed],valid,pair,prior),expanded=decision(rows,valid,pair,prior),
                unchecked=decision(rows,True,pair,prior))


def report():
    return {k:stress(*args) for k,*args in inputs()}


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
