"""IMP proposes guards for a second look, never pass/fail or a replacement answer."""
from collections import Counter
from .plant import require, version


def _guards(trials, minimum, penalty):
    support = Counter()
    cost = Counter()
    for _, failed, signals in trials:
        (support if failed else cost).update(signals)
    return sorted(k for k in support if support[k] >= minimum and support[k] > cost[k]*penalty)


def learn(trials, scope):
    """Grouped exclusion. A correlated signal on a failed order is only a warning."""
    cases = list(trials)
    require(5 <= len(cases) <= 1000 and len({c[0] for c in cases}) == len(cases)
            and all(type(failed) is bool and signals == sorted(set(signals))
                    and all(type(k) is str and k for k in signals) for _, failed, signals in cases),
            "invalid or duplicate trial")
    grid = []
    for minimum in (2, 3, 4):
        for penalty in (1, 2, 4):
            hits = false = 0
            for i, (_, failed, tags) in enumerate(cases):
                rules = _guards(cases[:i]+cases[i+1:], minimum, penalty)
                if not set(rules).isdisjoint(tags):
                    hits += failed
                    false += not failed
            grid.append(dict(minimum=minimum, penalty=penalty, hits=hits, false=false,
                             value=hits-2*false))
    best = max(grid, key=lambda x: (x["value"], -x["false"], x["minimum"], x["penalty"]))
    guards = _guards(cases, best["minimum"], best["penalty"]) if best["value"] > 0 else []
    return dict(state="Proposed", version=1, scope=scope, orders=len(cases),
                failures=sum(f for _, f, _ in cases), experience=version(cases), scores=grid,
                selected=best, guards=guards)


def locate(rows, guards):
    """Return only positions which need review, including structurally conflicting choices."""
    counts = Counter(choice for choice, _ in rows)
    return [i for i, (choice, tags) in enumerate(rows)
            if counts[choice] > 1 or not set(guards).isdisjoint(tags)]
