"""Offline gates. Only an independent reader can accept a piece of prose."""
import json
import re
import subprocess

from cpe.generative.equipment import inspect
from cpe.studio import packet


def result(verdict, checked, *errors):
    return dict(verdict=verdict, checked=checked, errors=list(errors))


def maintenance(order, source, tests):
    # Only the original interface is read here. The candidate is parsed and run
    # by the isolated strict worker, never imported into this process.
    original = order["files"]["module.py"]
    signature = re.match(r"\s*def\s+([a-zA-Z_]\w*)\s*\(\s*([a-zA-Z_]\w*)\s*\)\s*:", original)
    public = order["examples"]
    if not signature or type(public) is not list or not public or type(tests) is not list:
        return result("Inconclusive", 0, "contract")
    cases = public + tests
    for item in cases:
        if (type(item) is not dict or item.keys() != {"args", "expected"}
                or type(item["args"]) is not list or len(item["args"]) != 1
                or type(item["args"][0]) is not list):
            return result("Inconclusive", 0, "test_contract")
    inputs = [json.dumps(t["args"], sort_keys=True, allow_nan=False) for t in cases]
    if not set(inputs[len(public):]).difference(inputs[:len(public)]):
        return result("Inconclusive", 0, "no_independent_input")
    name, arg = signature.groups()
    spec = dict(name=name, args=[arg], uses=[], tests=cases)
    try:
        outcome = inspect(source, [spec])
    except (subprocess.SubprocessError, OSError, ValueError):
        return result("Inconclusive", 0, "worker")
    # Never forward actual diagnostics, expected results, or failed input.
    if outcome == result("Pass", len(cases)) and type(outcome["checked"]) is int:
        return result("Pass", len(cases))
    if (isinstance(outcome, dict) and outcome.get("verdict") == "Fail"
            and type(outcome.get("checked")) is int and 0 <= outcome["checked"] <= len(cases)):
        return result("Fail", outcome["checked"], "program")
    return result("Inconclusive", 0, "worker")


_REF = re.compile(r"\[([a-zA-Z0-9_][a-zA-Z0-9_.-]*\.md)\]\s*")
_NUMBER = re.compile(r"(?:(?<!\d)[+−-])?(?:\d+(?:,\d{3})*(?:\.\d+)?|\.\d+)(?:\s*%)?")


def numbers(text):
    return {re.sub(r"\s+", "", s).replace("−", "-") for s in _NUMBER.findall(text)}


def writing(files, product):
    if type(files) is not dict or not all(type(v) is str for v in files.values()):
        return result("Inconclusive", 0, "sources")
    words, checked, cited = 0, 0, set()
    for line in product.splitlines():
        if not line.strip():
            continue
        checked += 1
        prose, sep, tail = line.strip().partition("[")
        if not re.search("[a-zA-Z]", prose) or re.search(r"[<>\]]|://|www\.|mailto:", prose, re.I):
            return result("Fail", checked, "plain_text")
        refs = sep + tail
        names = set(_REF.findall(refs))
        if not names or _REF.sub("", refs) or not names <= files.keys():
            return result("Fail", checked, "citation")
        supported = set().union(*(numbers(files[n]) for n in names))
        if numbers(prose) - supported:
            return result("Fail", checked, "numeric_support")
        cited.update(names)
        words += len(prose.split())
    if not 30 <= words <= 125 or len(cited) < 2:
        return result("Fail", checked, "scope")
    return result("Review", checked)


def evaluate(order, product, tests=None):
    """Return generic findings only. Never substitute mechanical checks for meaning."""
    if type(order) is dict and order.get("kind") == "investigation":
        receipt = packet.check(product)
        if receipt["verdict"] == "Pass":
            return result("Review", receipt["checked"])
        return receipt
    if type(product) is not str or not product.strip() or len(product) > 16000:
        return result("Fail", 0, "product")
    try:
        if order["kind"] == "maintenance":
            return maintenance(order, product, tests)
        if order["kind"] == "argument":
            if (any(not (c.isprintable() or c == "\n") for c in product)
                    or re.search(r"https?:|file:|www[.]|<[/!]?(?:script|html|iframe|img|a)\b[^>]*>|```", product, re.I)
                    or not 15 <= len(product.split()) <= 230):
                return result("Fail", 1, "plain proof")
            return result("Review", 1)
        if order["kind"] == "writing":
            return writing(order["files"], product)
    except (KeyError, TypeError, ValueError, RecursionError):
        return result("Inconclusive", 0, "contract")
    return result("Inconclusive", 0, "kind")
