"""Independent technical gates. Passing does not establish semantic adequacy."""
import ast
import json
import re
import subprocess

from ..generative import equipment
from ..plant import Halt
from . import packet


_CITE = re.compile(r"\[([a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}\.md)\] *")
_BAD_CHAR = re.compile(r"[^ -~\n‘’“”–—…]")
_LINK = re.compile(
    r"[<>\]\\]|(?:[a-z][a-z0-9+.-]*://|https?:|www\.|mailto:|javascript:|data:|file:)"
    r"|\b[a-z0-9-]+\.[a-z]{2,}\b|&(?:#[0-9]+|#x[0-9a-f]+|[a-z]+);", re.I)
_NUMBER = re.compile(
    r"(?:[+-] *)?(?:(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?|\.[0-9]+)"
    r"(?:[eE][+-]?[0-9]+)?(?: *%)?")


def _result(verdict, n=0, reason=None):
    return dict(verdict=verdict, checked=n, errors=[reason] if reason else [])


def _numbers(text):
    # Preserve polarity, decimal precision and units. Never match a substring of 123 or 12%.
    return {m.group().replace(" ", "") for m in _NUMBER.finditer(text)}


def _writing(files, product):
    if _BAD_CHAR.search(product):
        return _result("Fail", reason="non-plain text")
    evidence = {}
    checked = words = 0
    for line in product.split("\n"):
        line = line.strip()
        if not line:
            continue
        checked += 1
        body, mark, _ = line.partition("[")
        if not mark or not body.strip() or _LINK.search(body) or body.endswith("!"):
            return _result("Fail", checked, "plain prose and trailing citations required")
        pos = len(body)
        supported = set()
        while pos < len(line):
            match = _CITE.match(line, pos)
            if not match or match[1] not in files:
                return _result("Fail", checked, "invalid source reference")
            key = match[1]
            if key not in evidence:
                text = files[key]
                if type(text) is not str or not text.strip() or len(text) > 65536 or _BAD_CHAR.search(text):
                    return _result("Inconclusive", checked, "source unavailable")
                evidence[key] = _numbers(text)
            supported.update(evidence[key])
            pos = match.end()
        if not _numbers(body) <= supported:
            return _result("Fail", checked, "numeric claim not supported on line")
        words += len(body.split())
    if not 30 <= words <= 125:
        return _result("Fail", checked, "word count")
    if len(evidence) < 2:
        return _result("Fail", checked, "insufficient distinct sources")
    return _result("Pass", checked)


def _contract(source, examples):
    if type(source) is not str or len(source) > 8192 or type(examples) is not list or not examples:
        return None
    tree = ast.parse(source)
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        return None
    fn = tree.body[0]
    args = fn.args
    if (fn.decorator_list or fn.returns or getattr(fn, "type_params", ())
            or len(args.args) != 1 or args.args[0].annotation or args.defaults
            or args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg
            or any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n is not fn
                   for n in ast.walk(fn))):
        return None
    if any(type(e) is not dict or e.keys() != {"args", "expected"}
           or type(e["args"]) is not list or len(e["args"]) != 1 for e in examples):
        return None
    if len(json.dumps(examples, allow_nan=False)) > 65536:
        return None
    return dict(name=fn.name, args=[args.args[0].arg], uses=[], tests=examples)


def inspect(order, product: str) -> dict:
    """Report bounded facts only. Keep worker diagnostics and attachments private."""
    invalid = _result("Inconclusive", reason="invalid inspection input")
    if type(order) is not dict or type(order.get("files")) is not dict:
        return invalid
    if order.get("kind") == "investigation":
        return packet.check(product)
    if type(product) is not str or not product.strip() or len(product) > 16384:
        return _result("Fail", reason="invalid product")
    files = order["files"]
    if order.get("kind") == "design":
        from ..plant import decode
        try:
            obj = decode(product.encode())
            names = order["fields"]
            if (isinstance(obj,dict) and sorted(obj)==sorted(names)
                    and all(type(n) is int and abs(n)<10**31 for n in obj.values())):
                return _result("Pass",len(names))
        except (Halt,ValueError,KeyError,RecursionError,TypeError):
            pass
        return _result("Fail",1,"design interface")
    if order.get("kind") == "argument":
        if not 15 <= len(product.split()) <= 230 or re.search(
                r"[\x00-\x09\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]|://|www\.|<(?:html|script|img|iframe|a)\b[^>]*>|```", product, re.I):
            return _result("Fail", 1, "use short plain text")
        return _result("Pass", 1)
    if order.get("kind") == "writing":
        return _writing(files, product)
    if order.get("kind")=="library":
        try:
            specs = [dict(name=a["name"],args=["xs"],uses=[],tests=a["tests"]) for a in order["api"]]
            linked = order.get("linkage")=="dag/1"
            if (("linkage" in order and not linked)
                    or not (1<=len(specs)<=6 if linked else len(specs)==3)
                    or len({a["name"] for a in specs})!=len(specs) or any(not a["tests"] for a in specs)):
                return invalid
            from . import linked_worker
            result = (linked_worker if linked else equipment).inspect(product,specs)
            if equipment.passes(result,specs):
                return _result("Pass",result["checked"])
            if result.get("verdict")=="Fail":
                return _result("Fail",result["checked"],"implementation rejected")
        except (KeyError,TypeError,ValueError,subprocess.SubprocessError,OSError,Halt):
            pass
        return invalid
    if order.get("kind") != "maintenance":
        return invalid
    try:
        spec = _contract(files.get("module.py"), order.get("examples"))
        if not spec:
            return invalid
        # Only the pre-existing isolated worker compiles and executes the candidate.
        row = equipment.inspect(product, [spec])
        if type(row) is not dict:
            return invalid
        n = row.get("checked")
        if type(n) is not int or not 0 <= n <= len(spec["tests"]):
            return invalid
        if equipment.passes(row, [spec]):
            return _result("Pass", n)
        if row.get("verdict") == "Fail":
            return _result("Fail", n, "implementation rejected")
        return _result("Inconclusive", n, "incomplete inspection")
    except (SyntaxError, ValueError, TypeError, RecursionError, OSError, subprocess.SubprocessError, Halt):
        return invalid
