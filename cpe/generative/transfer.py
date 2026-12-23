"""XRI proposes matches on the current order only. L3 verifies the binding."""
from itertools import combinations
import operator
import re

from .. import stock
from ..plant import decode, require, version
from ..resources import Device, Need
from . import clarify, dataflow

MATCH = Need("match", "recipes", "series->bindings/v1", "observational/v1", "production")


def compose(vectors, target):
    """Canonical commutative sum, both orders for subtraction. At most 1488 comparisons."""
    choices = []
    for left, right in combinations(sorted(vectors), 2):
        for op, fn, a, b in (("plus", operator.add, left, right),
                             ("minus", operator.sub, left, right),
                             ("minus", operator.sub, right, left)):
            if tuple(map(fn, vectors[a], vectors[b])) == target:
                choices.append((op, [a, b]))
    return choices


def match(api, book, combine=False):
    """One vote per approved recipe, not per historical occurrence."""
    dataflow.domain(api)
    stock.validate(book)
    require(len(api["tests"]) == 5 and len(api["args"]) == 1, "transfer scope")
    name, = api["args"]
    tests = api["tests"]
    vectors = {}
    for key, entry in book["entries"].items():
        if key not in book["withdrawn"]:
            vectors[key] = tuple(clarify.vector(entry["term"], stock.PORT, row["args"]) for row in tests)
    selected, counts, comparisons = {}, {}, 0
    for field in api["fields"]:
        target = tuple(row["expected"][field] for row in tests)
        fits = [("direct", [k]) for k in sorted(vectors) if vectors[k] == target]
        if combine and not fits:
            fits = compose(vectors, target)
            comparisons += 3*len(vectors)*(len(vectors)-1)//2
        counts[field] = len(fits)
        if len(fits) == 1:
            op, ids = fits[0]
            parts = [book["entries"][k]["term"] for k in ids]
            term = parts[0] if op == "direct" else op + "(" + ",".join(parts) + ")"
            selected[field] = dict(ids=ids, op=op, term=re.sub(r"\bseries\b", name, term))
    extra = dict(pairs=comparisons) if combine else {}
    return dict(stock=version(book), epoch=book["epoch"], interface=version(api),
                candidates=len(vectors), fits=counts, selected=selected, **extra)


DEVICE = Device("transfer-v1", MATCH, frozenset({"L3"}), match, capacity=1)


COMPOSER = Device("transfer-compose-v1", MATCH, frozenset({"L3"}),
                  lambda api, book: match(api, book, True), capacity=1)


def inspect(meter, api, combine=False):
    installed = COMPOSER if combine else DEVICE
    meter.bank.items[installed.identity] = installed
    device = meter.bank.allocate(meter.guard, MATCH, "L3", installed.identity)
    result = device.run(api, decode(meter.guard.pins.raw["stock"]))
    meter.log.send("observation", "XRI", "L3", "Matched", call=meter.guard.calls,
                   node="transfer", device=device.identity, **result)
    meter.guard.check()
    return result


def check(api, pins, assets, locked, combine):
    book = decode(pins.raw["stock"])
    require(assets["stock"] == pins.hashes["stock"] and version(assets) == version(match(api, book, combine))
            and locked == {k: v["term"] for k, v in assets["selected"].items()},
            "unauthorized transfer")


def exclusions(api, pins, terms):
    book = decode(pins.raw["stock"])
    if book["withdrawn"]:
        prohibited = {book["entries"][k]["term"] for k in book["withdrawn"]}
        for term in terms.values():
            portable = stock.portable(api, term)
            require(not any(re.search(r"(?<![a-z0-9_])"+re.escape(t), portable)
                            for t in prohibited), "withdrawn recipe")
