"""XRI proposes matches on the current order only. L3 verifies the binding."""
import re

from .. import stock
from ..plant import decode, require, version
from ..resources import Device, Need
from . import clarify, dataflow

MATCH = Need("match", "recipes", "series->bindings/v1", "observational/v1", "production")


def match(api, book):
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
    selected, counts = {}, {}
    for field in api["fields"]:
        target = tuple(row["expected"][field] for row in tests)
        fits = [k for k in sorted(vectors) if vectors[k] == target]
        counts[field] = len(fits)
        if len(fits) == 1:
            term = book["entries"][fits[0]]["term"]
            selected[field] = dict(ids=fits, op="direct", term=re.sub(r"\bseries\b", name, term))
    return dict(stock=version(book), epoch=book["epoch"], interface=version(api),
                candidates=len(vectors), fits=counts, selected=selected)


DEVICE = Device("transfer-v1", MATCH, frozenset({"L3"}), match, capacity=1)


def inspect(meter, api):
    meter.bank.items[DEVICE.identity] = DEVICE
    device = meter.bank.allocate(meter.guard, MATCH, "L3", DEVICE.identity)
    result = device.run(api, decode(meter.guard.pins.raw["stock"]))
    meter.log.send("observation", "XRI", "L3", "Matched", call=meter.guard.calls,
                   node="transfer", device=device.identity, **result)
    meter.guard.check()
    return result


def check(api, pins, assets, locked):
    book = decode(pins.raw["stock"])
    require(assets["stock"] == pins.hashes["stock"] and version(assets) == version(match(api, book))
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
