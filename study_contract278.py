"""Public G1 only. A collision rules out a deterministic function of one report.
No inference, candidate execution, evaluation marks, or policy selection.
"""
from collections import Counter
from itertools import permutations
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import components, mapchain, reframe


def sources():
    for n,key in ((238,"q1"),(238,"q2"),(245,"q1"),(255,"q2")):
        yield n,key,False
    for n in range(259,278,2):
        for key in (("q1","q2","q3") if n==275 else ("q1","q2")):
            yield n,key,True


def aligned(order, provider, target):
    examples = {a["name"]:a["tests"] for a in order["api"]}
    source = {version(t["args"]):t["expected"] for t in examples[provider]}
    keys = [version(t["args"]) for t in examples[target]]
    require(len(set(keys))==len(keys)==len(examples[provider]) and set(keys)==source.keys(),
            "missing or ambiguous public input")
    return [(source[key],t["expected"]) for key,t in zip(keys,examples[target])]


def contrast(order, provider, target):
    pairs = aligned(order,provider,target)
    result = components.scope(order,provider,target)
    witness = reframe.insufficiency(order,provider,target)
    require(witness==result.get("cases"),"direction mismatch")
    if witness:
        (x,y),(u,v) = [pairs[i-1] for i in witness]
        require(encode(x)==encode(u) and encode(y)!=encode(v),"invalid witness")
        result.update(same=x,different=[y,v])
    return dict(provider=provider,target=target,cases_checked=len(pairs),
                distinct_supplies=len({version(x) for x,y in pairs}),**result)


def restricted(order,scope):
    # Analyst-specified examples of G1-licensed restrictions, not general gates.
    a,b = order["api"]
    items = []
    for i,((xs,ys),t) in enumerate(zip(aligned(order,a["name"],b["name"]),b["tests"]),1):
        values, = t["args"]
        require(len(xs)==len(ys)==len(values)>0,"one result per item")
        for j,(x,y,v) in enumerate(zip(xs,ys,values),1):
            if scope=="first check" and j>1:
                break
            items.append(dict(case=i,index=j,input=v,supply=x,required=y))
    first,second = mapchain.conflict([t["supply"] for t in items],[t["required"] for t in items])
    return dict(scope=scope,provider=a["name"],target=b["name"],
                observed=len(items),witness=[items[first-1],items[second-1]])


def study():
    cases,limited,counts = {},{},Counter()
    for n,key,panel in sources():
        era = "e"+str(n)
        label = era+"/"+key
        raw = read(Path("examples",era,key+".json"))
        if panel:
            with ZipFile(Path("records",era,"baseretunea.zip")) as z:
                require(z.read(key+"/input.json")==raw,"different production input")
        order = decode(raw)
        a,b = order["api"]
        directions = [contrast(order,x,y) for x,y in permutations((a["name"],b["name"]))]
        cases[label] = dict(g1=digest(raw),panel=panel,directions=directions)
        if panel:
            counts.update(r["reason"] for r in directions)
        if label=="e238/q1":
            limited[label] = restricted(order,"each pot")
        if label=="e275/q2":
            limited[label] = restricted(order,"first check")
    return dict(orders=cases,retune_counts=counts,assisted_restrictions=limited)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
