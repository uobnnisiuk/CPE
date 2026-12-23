"""L0 bounded example-guided search. No candidate Python execution.

Propagate finite observations over trusted operators. Equal vectors are a
search heuristic, not an assertion of semantic or contractual equivalence.
"""
from itertools import accumulate
import operator
import re

from ..plant import require
from ..resources import Device, Need
from . import dataflow

SEARCH = Need("synthesize", "finite observations", "public->options/v1", "advisory/v1", "production")
WIDTH, DEPTH, OPTIONS = 600, 4, 6
BUDGET = 30000
UNARY = {
    "diff": lambda a: tuple(y-x for x, y in zip(a, a[1:])),
    "prefix": lambda a: tuple(accumulate(a)),
    "abs": lambda a: tuple(map(abs, a)),
    "neg": lambda a: tuple(map(operator.neg, a)),
    "unique": lambda a: tuple(dict.fromkeys(a)),
    "sort": lambda a: tuple(sorted(a)),
    "reverse": lambda a: a[::-1],
}
FILTER = dict(gt=operator.gt, ge=operator.ge, lt=operator.lt, le=operator.le,
              eq=operator.eq, ne=operator.ne)
MAP = dict(sub=operator.sub, add=operator.add, mul=operator.mul)
REDUCE = {"count": len, "sum": sum, "min": lambda a: min(a, default=0),
          "max": lambda a: max(a, default=0)}


def neighbors(name, obs, params):
    for op, transform in UNARY.items():
        yield f"{op}({name})", tuple(map(transform, obs))
    for arg, values in params.items():
        for op, pred in FILTER.items():
            yield f"{op}({name},{arg})", tuple(tuple(v for v in a if pred(v, k))
                                               for a, k in zip(obs, values))
        if arg != "0":
            for op, transform in MAP.items():
                yield f"{op}({name},{arg})", tuple(tuple(transform(v, k) for v in a)
                                                    for a, k in zip(obs, values))


def symbols(text):
    return set(re.findall(r"([a-z]+)\s*\(", text))


def search(api, fields, hints, *, probes=()):
    """Bounded breadth-first search, guided by operators in the first proposal.

    Never derive literals from expected values. Exclude input-specific tables,
    branches and indexes. Keep several explanations for the same target.
    """
    dataflow.domain(api)
    cases = api["tests"]
    # At inquiry time there may also be unlabelled owner-approved inputs.
    # Use their predictions for pruning, never to define a matching target.
    require(len(probes) <= 32, "probe capacity")
    inputs = [t["args"] for t in cases] + list(probes)
    start = tuple(tuple(args[0]) for args in inputs)
    params = {"0": [0]*len(inputs)}
    if len(api["args"]) == 2:
        params[api["args"][1]] = [args[1] for args in inputs]
    targets = {k: tuple(t["expected"][k] for t in cases) for k in fields}
    matches = {k: [] for k in fields}
    preferred = {k: symbols(hints.get(k, "")) for k in fields}
    ops = set.union(*preferred.values())
    seen, scalars = {start}, {}
    visited = reductions = combinations = 0
    frontier = [(api["args"][0], start)]

    predictions = {}

    def record(term, values):
        for field, expected in targets.items():
            if values[:len(cases)] == expected:
                matches[field].append(term)
                if probes:
                    predictions[term] = values[len(cases):]

    for depth in range(DEPTH+1):
        following = []
        for expr, obs in frontier:
            for name, reduce in REDUCE.items():
                values = tuple(map(reduce, obs))
                term = f"{name}({expr})"
                reductions += 1
                record(term, values)
                if depth <= 1:
                    scalars.setdefault(values, term)
            if depth == DEPTH or visited >= BUDGET:
                continue
            for name, child in neighbors(expr, obs, params):
                visited += 1
                if child not in seen:
                    seen.add(child)
                    following.append((name, child))
                if visited == BUDGET:
                    break
        # Keep the search stable across Python hash seeds.
        following.sort(key=lambda row: -len(symbols(row[0]) & ops))
        frontier = following[:WIDTH]
    for x, a in scalars.items():
        for y, b in scalars.items():
            if x != y:
                record(f"minus({a},{b})", tuple(map(operator.sub, x, y)))
                record(f"plus({a},{b})", tuple(map(operator.add, x, y)))
                combinations += 2
    # A shared intermediate is additional evidence, not acceptance. Compare
    # operation sets across simple explanations of different outputs.
    support = {}
    for k, rows in matches.items():
        length = min((x.count("(") for x in rows), default=0)
        support[k] = set().union(*(symbols(t) for t in rows if t.count("(") <= length))
    choices = {}
    for field, rows in matches.items():
        nearby = set().union(*(s for k, s in support.items() if k != field))
        rows.sort(key=lambda t: (t.count("("), -len(symbols(t) & preferred[field]),
                                 -len(symbols(t) & nearby), len(t), t))
        if probes:
            # One vote per distinct behavior across the question pool.
            representatives = {}
            for term in rows:
                representatives.setdefault(predictions[term], term)
            rows = list(representatives.values())
        choices[field] = rows[:OPTIONS]
    return dict(options=choices, alternatives={k: len(v) for k, v in matches.items()},
                transitions=visited, reductions=reductions, combinations=combinations)


DEVICE = Device("observations-v1", SEARCH, frozenset({"L3"}), search, capacity=1)


def decision(order, result, reason):
    api = order["interface"]
    options = result["options"]
    require(all(options.values()), "no consistent proposal")
    schema = dict(type="object", required=list(options), additionalProperties=False, properties={
        k: dict(type="integer", enum=list(range(-1, len(items)))) for k, items in options.items()})
    text = ("Select an implementation for each requested field. Output JSON with integer option "
            "indices (zero based). All candidates fit the examples. Use the meaning in the spec "
            "to distinguish them, preferring the simplest general one. Choose -1 only if none fits. "
            "diff = signed adjacent changes; prefix = running totals; unique = first occurrences; "
            "sort = ascending; neg and abs apply elementwise. gt ge lt le eq ne retain items "
            ">, >=, <, <=, ==, != the second argument. add sub mul are elementwise, "
            "count is length. Empty min or max = 0. plus and minus combine scalars.\n"
            + order["request"] + "\n" + api["spec"] + "\nPrevious failure: " + reason[:300])
    for key, choices in options.items():
        text += "\n" + key + ": " + api["fields"][key]
        text += "".join(f"\n{i}: {choice}" for i, choice in enumerate(choices))
    return dict(format="json", schema=schema, text=text)


def choose(result, indices):
    options = result["options"]
    require(type(indices) is dict and indices.keys() == options.keys(), "change scope")
    require(all(type(i) is int and 0 <= i < len(options[k]) for k, i in indices.items()),
            "no authorized choice")
    return {k: items[indices[k]] for k, items in options.items()}
