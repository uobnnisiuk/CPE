"""Data contracts and XRI devices for experiments over actual attachments."""
import csv
import io
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from ..plant import Halt, decode, encode, require, version
from ..resources import Device, Need


def parse(raw):
    try:
        return list(csv.reader(io.StringIO(raw, newline=""), strict=True))
    except csv.Error as exc:
        raise Halt("invalid CSV") from exc


def catalog(order):
    require(type(order) is dict and order.keys() == {"kind", "request", "files"}
            and order["kind"] == "investigation", "scope")
    files = order["files"]
    require(type(files) is dict and 1 <= len(files) <= 8
            and all(type(name) is str and re.fullmatch(r"[a-z][a-z0-9_]{0,23}\.(md|csv)", name)
                    and name != "sources.csv" and not name.startswith("sqlite_")
                    for name in files), "source names")
    require(all(type(s) is str and s.strip() and not re.search(r"[\ud800-\udfff]", s) and "<|" not in s and "\x00" not in s
                for s in [order["request"], *files.values()]) and len(order["request"]) <= 2400
            and sum(map(len, files.values())) <= 32000, "source bounds")
    docs, result = [], {}
    for name, raw in sorted(files.items()):
        if name.endswith(".md"):
            docs.append([name, raw.splitlines()[0].lstrip("# ").strip(), raw])
            continue
        head, *rows = parse(raw)
        require(1 <= len(head) <= 12 and 1 <= len(rows) <= 1500 and
                all(re.fullmatch("[a-zA-Z][a-zA-Z0-9_]{0,47}", h) for h in head)
                and len(set(h.lower() for h in head)) == len(head), "invalid schema")
        require(all(len(row) == len(head) and
                    all(x.isprintable() and len(x) <= 240 for x in row) for row in rows), "bad CSV")
        types = []
        for i in range(len(head)):
            numeric = all(re.fullmatch(r"0|-?[1-9][0-9]{0,14}", r[i]) for r in rows)
            if numeric:
                for r in rows:
                    r[i] = int(r[i])
            types.append("int" if numeric else "text")
        result[name[:-4]] = dict(columns=head, types=types, rows=rows)
    if docs:
        result["sources"] = dict(columns=["filename", "title", "body"], types=["text"]*3, rows=docs)
    return result


def run(order, op, code):
    require(op in ("python", "sql") and type(code) is str and 0 < len(code) <= 3200 and
            "<|" not in code and "\x00" not in code, "invalid analysis")
    payload = encode(dict(op=op, query=code, tables=catalog(order)))
    require(len(payload) < 500000, "worker input limit")
    try:
        with TemporaryDirectory() as temp:
            call = subprocess.run([sys.executable, "-I", "-B", "-S", Path(__file__).with_name("table_worker.py")],
                                  cwd=temp, env={}, input=payload, capture_output=True, timeout=4, check=True)
        answer = decode(call.stdout)
        require("<|" not in str(answer), "unsafe observation")
        return answer
    except (ValueError, OSError, Halt, subprocess.SubprocessError):
        return dict(status="unavailable", reason="isolation, data or resource limit")


def device(op):
    need = Need("measure", op, "attachments/1", "contrast/1", "production")
    return Device("measure-"+op+"/1", need, frozenset({"L1"}), lambda order, code: run(order, op, code))


DEVICES = {op: device(op) for op in ("python", "sql")}


def record(order, op, code, hypothesis, observed):
    """Conservatively depend on the entire order, even if a relation wasn't read."""
    claim = dict(scope="row multiset changed under removal only", order=version(order),
                 sources={k: version(v) for k, v in order["files"].items()},
                 method=op, program=code, hypothesis=hypothesis, result=observed)
    return dict(data=claim, ref=version(claim))


def retrieve(order, entry, ref):
    data = entry["data"]
    require(entry["ref"] == version(data) == ref and data["order"] == version(order)
            and data["result"]["status"] == "sensitive", "stale or unconfirmed observation")
    return data["result"]


def diagnosis(product):
    # Production feedback. The independent packet inspector owns admissibility.
    doc = decode(product.encode())
    text = doc["report.txt"]
    rows = parse(doc["table.csv"])
    errors = []
    if not 40 <= len(text.split()) <= 160:
        errors.append("40-160 words required")
    if re.search(r"[<>\[\]*\x60]|://|\b[a-z0-9-]+\.[a-z]{2,}\b|^ *(?:#|[-+] |\d+[.)] )", text, re.I | re.M):
        errors.append("use plain prose without markup or file references")
    if not 2 <= len(rows) <= 17 or not 1 <= len(rows[0]) <= 10 or any(len(r) != len(rows[0]) for r in rows):
        errors.append("bad table shape")
    return dict(verdict="Fail" if errors else "Pass", errors=errors, checked=len(rows))
