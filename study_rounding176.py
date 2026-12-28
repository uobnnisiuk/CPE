"""Post-seal scope check for the supported function, separate from old acceptance."""
from fractions import Fraction
from functools import lru_cache
from itertools import product
from math import floor
from pathlib import Path
import sys

from cpe.plant import digest, encode, require
from cross_capacity176 import baseline, check, TARGET
from study_movement153 import outcomes


def study(path, *, arm=None):
    diagnostic = check(path, arm=arm)
    return scope(diagnostic)


def scope(diagnostic):
    order, base = baseline()
    # Only the named output is examined. Keep the entire module for the sandbox.
    require(order["api"][0]["name"] == TARGET, "changed output order")
    pairs = list(product(range(0,101,5), repeat=2))
    cases = [dict(args=[[f"1 8 {a}", f"1 8 {b}"]],
                  expected=[floor(Fraction(a*b,100)+Fraction(1,2))]*8)
             for a,b in pairs]
    ties = {i for i,(a,b) in enumerate(pairs) if a*b % 100 == 50}

    @lru_cache(maxsize=16)
    def count(source):
        ok = set()
        for start in range(0,len(cases),21):
            # The worker requires at least one check for every export. Keep one
            # public smoke case for other functions outside the counted prefix.
            batch = {api["name"]: api["tests"][:1] for api in order["api"]}
            batch[TARGET] = cases[start:start+21]
            passed = outcomes(order,source,batch)
            if passed is None:
                return dict(product=digest(source.encode()), passed=None, ties_passed=None,
                            first_miss=None)
            ok.update(i-1+start for i in passed if i<=len(batch[TARGET]))
        return dict(product=digest(source.encode()), passed=len(ok), ties_passed=len(ok & ties),
                    first_miss=next((p for i,p in enumerate(pairs) if i not in ok), None))

    rows = {}
    for stage, entries in diagnostic["stages"].items():
        rows[stage] = {seed:count(e["session"]["product"]) for seed,e in entries.items()}
    sessions = [e["session"] for entries in diagnostic["stages"].values() for e in entries.values()]
    return dict(target=TARGET, pairs=len(cases), ties=len(ties), before=count(base["text"]), stages=rows,
                diagnostic_cost={k: sum(s[k] for s in sessions) for k in ("input","output","wall_ns")})


if __name__ == "__main__":
    if sys.argv[1] == "--compare":
        from cross_capacity177 import ARMS
        result = {arm:study(Path(sys.argv[2])/(arm+".json"), arm=arm) for arm in ARMS}
    else:
        result = study(Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(result))
