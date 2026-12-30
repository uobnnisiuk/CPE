"""Minimize a previously witnessed metamorphic violation, without carrying labels.

The researcher selected the permutation law. Every subsequence in this order
is itself a legal log beginning with free booths. New labels are never inferred
by deleting entries of a previously observed output.
"""
from itertools import combinations
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import linked_worker
from study_sensitivity221 import predict
from study_states221 import NAMES, public_words, rename


def collect(sessions):
    root = Path("records/e220")
    products = decode(read(root/"clock.json"))["trials"]
    rows = decode(read(root/"swap.json"))["blocks"]["b"]["cases"]
    calls, cache = 0, {}

    def measure(label, word):
        nonlocal calls
        key = label,word
        if key not in cache:
            src = products[label]["changes"]["after"]["combined"]["text"]
            require(version(src)==rows[label+"-after-combined"]["product"],"product drift")
            pair = [word,tuple(rename(a,p) for a in word)]
            runs = [linked_worker.sample(src,dict(names=NAMES,probes=pair)) for _ in range(2)]
            require(runs[0] and len(runs[0])==2 and encode(runs[0])==encode(runs[1]),
                    "unstable or incomplete")
            calls += 2
            left,right = runs[0]
            cache[key] = dict(inputs=pair,outputs=runs[0],diff=[n for n in NAMES
                                                               if version(left[n])!=version(right[n])])
        return cache[key]

    original = next(r for r in rows["b3-after-combined"]["changes"] if NAMES[0] in r["failed"])
    xs = public_words()[original["case"]-1]
    a,b = original["pair"]
    p = tuple({a:b,b:a}.get(i,i) for i in (1,2,3))
    require(NAMES[0] in measure("b3",xs)["diff"],"source example not reproduced")
    short = next(word for n in range(len(xs)+1) for word in combinations(xs,n)
                 if NAMES[0] in measure("b3",word)["diff"])
    latest,prior = measure("b3",short),measure("b2",short)
    tests = {}
    for label,row in sorted(sessions.items()):
        workers,values = predict(row["spec"],latest["inputs"])
        aligned = [values[w] for w in latest["inputs"]]
        tests[label] = dict(workers=workers, predictions=aligned, consistent=[
            k for k,r in (("b2",prior),("b3",latest)) if all(
                "value" in v and version(v["value"])==version(out[NAMES[0]])
                for v,out in zip(aligned,r["outputs"],strict=True))])
    return dict(pair=original["pair"],original=measure("b3",xs),short=latest,previous=prior,
                workers=calls,distinct_pairs=len(cache),checks=tests)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(collect(decode(read(Path(sys.argv[1]))))))
