"""Offline gates. Only an independent reader can accept a piece of prose."""
import json
import keyword
import re
import subprocess

from cpe.generative.equipment import inspect
from cpe.studio import packet


def result(verdict, checked, *errors):
    return dict(verdict=verdict, checked=checked, errors=list(errors))


def _list_case(item):
    return (type(item) is dict and item.keys() == {"args", "expected"}
            and type(item["args"]) is list and len(item["args"]) == 1
            and type(item["args"][0]) is list)


def maintenance(order, source, tests):
    # Only the original interface is read here. The candidate is parsed and run
    # by the isolated strict worker, never imported into this process.
    original = order["files"]["module.py"]
    signature = re.match(r"\s*def\s+([a-zA-Z_]\w*)\s*\(\s*([a-zA-Z_]\w*)\s*\)\s*:", original)
    public = order["examples"]
    if not signature or type(public) is not list or not public or type(tests) is not list:
        return result("Inconclusive", 0, "contract")
    cases = public + tests
    if not all(map(_list_case, cases)):
        return result("Inconclusive", 0, "test_contract")
    inputs = [json.dumps(t["args"], sort_keys=True, allow_nan=False) for t in cases]
    if not set(inputs[len(public):]).difference(inputs[:len(public)]):
        return result("Inconclusive", 0, "no_independent_input")
    name, arg = signature.groups()
    spec = dict(name=name, args=[arg], uses=[], tests=cases)
    return _program(source, [spec])


def library(order, source, tests):
    """Fix the complete interface from the public order before running any code."""
    api = order["api"]
    linked = order.get("linkage") == "dag/1"
    if (type(api) is not list or ("linkage" in order and not linked)
            or not (1 <= len(api) <= 6 if linked else len(api)==3)
            or type(tests) is not dict or len(tests) != len(api)):
        return result("Inconclusive", 0, "contract")
    specs = []
    names = set()
    for entry in api:
        if type(entry) is not dict or entry.keys() != {"name", "purpose", "tests"}:
            return result("Inconclusive", 0, "contract")
        name, purpose, public = entry["name"], entry["purpose"], entry["tests"]
        if (type(name) is not str or not name.isidentifier() or keyword.iskeyword(name)
                or name.startswith("__") or name == "xs" or name in names or name not in tests
                or type(purpose) is not str or not purpose.strip()
                or type(public) is not list or not public or type(tests[name]) is not list):
            return result("Inconclusive", 0, "contract")
        names.add(name)
        cases = public + tests[name]
        answers = {}
        independent = 0
        for i, item in enumerate(cases):
            if not _list_case(item):
                return result("Inconclusive", 0, "test_contract")
            key = json.dumps(item["args"], sort_keys=True, allow_nan=False)
            value = json.dumps(item["expected"], sort_keys=True, allow_nan=False)
            # Reject coercions at the worker boundary, e.g. tuples becoming lists.
            if json.loads(key) != item["args"] or json.loads(value) != item["expected"]:
                return result("Inconclusive", 0, "test_contract")
            if i >= len(public) and key not in answers:
                independent += 1
            if answers.setdefault(key, value) != value:
                return result("Inconclusive", 0, "test_contract")
        if independent < 5:
            return result("Inconclusive", 0, "no_independent_input")
        specs.append(dict(name=name, args=["xs"], uses=[], tests=cases))
    return _program(source, specs, linked=linked)


def _program(source, specs, *, linked=False):
    total = sum(len(spec["tests"]) for spec in specs)
    try:
        from cpe.studio import linked_worker
        outcome = (linked_worker.inspect if linked else inspect)(source, specs)
    except (subprocess.SubprocessError, OSError, ValueError):
        return result("Inconclusive", 0, "worker")
    # Never forward actual diagnostics, expected results, or failed input.
    if outcome == result("Pass", total) and type(outcome["checked"]) is int:
        return result("Pass", total)
    if (isinstance(outcome, dict) and outcome.get("verdict") == "Fail"
            and type(outcome.get("checked")) is int and 0 <= outcome["checked"] <= total):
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
        if order["kind"] == "design":
            fields = set(order["fields"])
            def row(x):
                return (type(x) is dict and x.keys()==fields
                        and all(type(v) is int and abs(v)<10**31 for v in x.values()))
            if not (type(tests) is list and 1<=len(tests)<=100 and all(map(row,tests))):
                return result("Inconclusive",0,"unavailable design criteria")
            # Inspect all pairs before constructing an object to reject duplicate fields.
            try:
                pairs = json.loads(product,object_pairs_hook=list)
                if not (type(pairs) is list and len(pairs)==len(fields)
                        and all(type(p) is tuple for p in pairs) and row(dict(pairs))):
                    return result("Fail",1,"interface")
            except (ValueError,TypeError,RecursionError):
                return result("Fail",1,"interface")
            if dict(pairs) in tests:
                return result("Pass",len(fields)+1)
            return result("Fail",len(fields)+1,"requirements")
        if order["kind"] == "maintenance":
            return maintenance(order, product, tests)
        if order["kind"] == "library":
            return library(order, product, tests)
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
