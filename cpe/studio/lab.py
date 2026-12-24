"""Closed workbench. Read-only attachments plus private, versioned objects. No path API."""
import re
import subprocess
from ..plant import Halt, decode, version
from ..generative.equipment import inspect
from ..resources import Need, Device
from . import instruments as io

LAB = Need("explore", "lab", "proposal/1", "observation/1", "production")
HELP = {
    "search": "keywords to find exact source passages across files",
    "read": "name of an attachment or a saved note or version",
    "experiment": "a short Python function def trial(): with no arguments returning a simple value. "
                  "No imports, file access, nested functions or exceptions. Use actual inputs and check the premises",
    "compare": "two concrete numeric expressions separated by =. Use only integers, + - * / ** and parentheses",
    "test": "one fresh input list as JSON to exercise the implementation",
    "note": "a short working note or hypothesis to save for later",
    "draft": "your solution approach or precise changes. A separate writing step will implement them and run checks",
    "submit": "a brief reason to keep the checked draft unchanged and finish"
}


def actions(order, current, checked):
    ops = ["experiment", "search", "read", "compare", "note", "draft"]
    if order["kind"] == io.CODE:
        ops.append("test")
    if current and checked:
        ops.append("submit")
    return ops


def source_search(files, words):
    tokens = set(re.findall(r"[a-z0-9%]+", words.lower()))
    entries = []
    for k, text in sorted(files.items()):
        for n, part in enumerate(re.split(r"(?<=[.?!])\s+|\n+", text), 1):
            overlap = sorted(tokens.intersection(re.findall(r"[a-z0-9%]+", part.lower())))
            if overlap:
                entries.append((-len(overlap), k, n, part, overlap))
    return [dict(file=k, part=n, excerpt=part[:340], matched=common[:10])
            for _, k, n, part, common in sorted(entries)[:6]]


def experiment(order, action, body, prediction, draft):
    # The worker only sees code and explicit arguments. None never constitutes
    # a positive finding without a prediction. Answers cannot become QA tests.
    source, name, params, args = body, "trial", [], []
    if action == "test":
        seq = decode(body.encode())
        if not io.sample(seq):
            return dict(status="invalid sample")
        source = draft or order["files"]["module.py"]
        spec = io.signature(order)
        name, params, args = spec["name"], spec["args"], [seq]
    claimed = prediction.strip() != ""
    value = decode(prediction.encode()) if claimed else None
    spec = dict(name=name, args=params, uses=[], tests=[dict(args=args, expected=value)])
    report = inspect(source, [spec], observe=True)
    if report["verdict"] == "Pass":
        status = "prediction matched on one example" if claimed else "observed None"
    elif report["verdict"] == "Fail" and any(" actual=" in s for s in report["errors"]):
        status = "prediction contradicted" if claimed else "observed (ignore expected=None)"
    else:
        status = "unavailable"
    return dict(status=status, source=version(source), observation=report["errors"][:1])


def operate(order, op, body, prediction, shelf, draft):
    if op == "read":
        item = order["files"].get(body, shelf.get(body))
        return dict(status="read", content=item) if item is not None else dict(status="unknown item")
    if op == "search":
        hits = source_search(order["files"], body)
        return dict(status="matches" if hits else "no matches", passages=hits)
    if op == "compare":
        from .rational import probe
        parts = body.split("=")
        return probe(*parts) if len(parts) == 2 else dict(status="unavailable")
    if op == "experiment" or (op == "test" and order["kind"] == io.CODE):
        try:
            return experiment(order, op, body, prediction, draft)
        except (ValueError, Halt, RecursionError, OverflowError, OSError, subprocess.SubprocessError):
            return dict(status="unusable experiment")
    return dict(status="denied")


DEVICE = Device("lab/1", LAB, frozenset({"L1"}), operate)
