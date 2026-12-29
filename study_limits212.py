"""Public-only applicability of the observed series operators, before any draft exists."""
from collections import Counter
from itertools import permutations
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import composition
from study_coverage212 import ERAS


def aligned(provider, target):
    """Use only the specified example values; no implementation or hidden oracle."""
    given = {version(t["args"]):t["expected"] for t in provider["tests"]}
    examples = []
    for t in target["tests"]:
        xs, = t["args"]
        column = given.get(version(t["args"]))
        output = t["expected"]
        if not all(type(s) is list and all(type(v) is int for v in s)
                   for s in (xs,column,output)):
            return "different input or type", []
        if len(xs)!=len(column) or len(output)>len(xs):
            return "different length", []
        examples.append(dict(xs=xs,history=column,needed=output))
    if (sum(bool(e["xs"]) for e in examples)<2 or not any(e["needed"] for e in examples)
            or sum(len(e["xs"]) for e in examples)>256):
        return "outside observation limits", []
    options = composition.matches(dict(provider=provider["name"],target=target["name"],examples=examples))
    if options is None:
        return "ambiguous", []
    return ("matched" if options else "no operator"), options


def limit():
    by_order, counts = {}, Counter()
    for era,n in ERAS.items():
        for i in range(1,n+1):
            order = decode(read(Path(f"examples/e{era}/q{i}.json")))
            require(len(order["api"])==2 and order["linkage"]=="dag/1","order shape")
            directions = []
            for provider,target in permutations(order["api"]):
                status,options = aligned(provider,target)
                directions.append(dict(provider=provider["name"],target=target["name"],
                                       status=status,options=options))
            statuses = {d["status"] for d in directions}
            category = next((s for s in ("matched","ambiguous","no operator") if s in statuses),
                            "no alignment")
            by_order[f"e{era}-q{i}"] = dict(category=category,directions=directions)
            counts[category] += 1
    return dict(orders=by_order,counts=dict(counts))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(limit()))
