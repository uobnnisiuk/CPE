"""Post-seal only. Derive short trips from the public rail order. No QA access."""
from itertools import product
from pathlib import Path
import sys

from cpe.plant import digest, encode, require, version
from cpe.studio import branching, instruments
from study_outcome import receipts


def expected(xs):
    edges = list(zip([0]+xs, xs))
    distances = [abs(b-a) for a,b in edges]
    moves = [(i,b>a) for i,(a,b) in enumerate(edges,1) if a!=b]
    changes = [i for (_,old),(i,new) in zip(moves,moves[1:]) if old!=new]
    return dict(bay_distances=distances,direction_changes=changes)


def report():
    trips = [list(xs) for xs in product(range(3),repeat=3)]
    results = {}
    for mode in ("baseunita","baseunitb","basepoola","basepoolb"):
        order,book,calls = receipts(Path("records/e203"),mode,"q1")
        api = [dict(a,tests=[dict(args=[xs],expected=expected(xs)[a["name"]])
                            for xs in trips]) for a in order["api"]]
        probe = dict(order,api=api)
        def observe(source):
            screen = instruments.incident(probe,source)
            require(screen["checked"]==2*len(trips),"unobserved trip")
            checks = branching.trace(probe,screen)["conditions"]
            failures = [dict(api=row["name"],xs=trips[row["case"]-1],result=row["result"])
                        for row in checks if row["result"]!="passed"]
            return dict(product=digest(source.encode()),checked=screen["checked"],failures=failures)
        results[mode] = dict(initial=observe(book["attempts"][0]["text"]),
                             selected=observe(book["current"]),
                             calls=[dict(node=c["node"],seed=c["seed"],prompt=version(c["message"]))
                                    for c in calls])
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
