"""Offline E53 patch diagnostic. Run after grading with python3 verify_directory_product.py.

Only final drafts are measured, regardless of release. Nothing feeds back into
selection or grading. Related cases share inputs and expected outputs. Counts
cover only checked calls, since the sandbox stops early on input mutation.
Assume lists of strings, Python str.strip() with empty results dropped, and
len() in Unicode code points (not screen columns), as in the supplied module.
"""
from collections import Counter
from hashlib import sha256
from io import BytesIO
from itertools import product
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

from cpe.generative.equipment import inspect, passes


ROOT = Path(__file__).resolve().parent / "records/e53"
MODES = ("wide", "recast", "adaptive")


def reference(names):
    """For already clean names, take the longest legal prefix at each break."""
    lines = []
    while names:
        end = max((n for n in range(2, len(names) + 1)
                   if len(" ".join(names[:n])) <= 12), default=1)
        lines.append(" ".join(names[:end]))
        names = names[end:]
    return lines


def inputs():
    yield []
    yield ["Lobby"]
    yield ["X" * 12]
    yield ["X" * 76]
    yield ["B"] * 14
    yield ["North", "A  B", "North", "A  B", "C"]
    yield ["Upper Hall", "East Wing", "Z", "South Hall", "Z"]
    yield ["F-3", "R&D", "a\tb", "A/B", "3.14"]
    yield ["会議室", "東" * 8, "é", "Cafe\u0301", "🔑" * 13]
    yield ["X", "Long Room Name", "Y" * 13, "A", "A"]
    for a, b in product(range(1, 15), repeat=2):
        yield ["A" * a, "B" * b]
    for a, b, c in product((1, 2, 4, 5, 6, 9, 11, 12, 13), repeat=3):
        yield ["A" * a, "B" * b, "C" * c]


def cases():
    for names in inputs():
        lines = reference(names)
        yield "reference", dict(args=[names], expected=lines)
        # Padding and interspersed blanks must leave the layout unchanged.
        padded = ["", "\t "]
        for name in names:
            padded.extend([" \t" + name + "\n ", "\u3000"])
        yield "cleanup", dict(args=[padded], expected=lines)
        # A scrolling name isolates the layouts on either side of it.
        barrier = ["S" * 13]
        yield "scroll", dict(args=[names + barrier + names], expected=lines + barrier + lines)


def measure(source, families, tests):
    row = dict(checked=0, failed=0, first_counterexample=None)
    if source is None:
        return dict(row, verdict="NoCandidate")
    row["source_sha256"] = sha256(source.encode()).hexdigest()
    functions = [dict(name="directory_lines", args=["names"], uses=[], tests=tests)]
    try:
        result = inspect(source, functions, observe=True)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return dict(row, verdict="Inconclusive", reason=type(exc).__name__)
    if passes(result, functions):
        return dict(row, verdict="Pass", checked=len(tests))
    if result["verdict"] == "Pass":
        return dict(row, verdict="Inconclusive", reason="incomplete worker pass")
    failures = result.get("failures", [])
    row.update(verdict=result["verdict"], checked=result["checked"], failed=len(failures))
    if failures:
        row["failed_by_family"] = Counter(families[i-1] for i, _ in failures)
        index, detail = failures[0]
        row["first_counterexample"] = dict(index=index, family=families[index-1],
                                          **tests[index-1], diagnostic=detail)
    else:
        row["reason"] = result["errors"]
    return row


def report(root):
    results = json.loads((root / "results.json").read_bytes())
    families, tests = zip(*cases())
    rows = {}
    for mode in MODES:
        blob = (root / (mode + ".zip")).read_bytes()
        if sha256(blob).hexdigest() != results["archives"][mode]:
            raise ValueError("archive checksum mismatch for " + mode)
        with ZipFile(BytesIO(blob)) as archive:
            material = json.loads(archive.read("patch/runs/job/g3.json"))["material"]
        source = material["current"] if material else None
        rows[mode] = measure(source, families, tests)
        rows[mode]["delivered"] = bool(results["arms"][mode]["patch"]["file"])
    return dict(planned_per_mode=len(tests), planned_by_family=Counter(families), modes=rows)


if __name__ == "__main__":
    print(json.dumps(report(ROOT), indent=2))
