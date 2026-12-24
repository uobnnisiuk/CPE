"""Offline E54 diagnostic. Run python3 verify_receipt_product.py after grading.

Check the final upgrade draft in each archive, even if it was withheld. Nothing
feeds back into selection or grading. Assume lists of valid scans, str.strip()
on the entire scan, and case-sensitive codes. No malformed scans are tested.
Cases are related, and input mutation can stop the worker before the end.
"""
from collections import Counter
from hashlib import sha256
from io import BytesIO
from itertools import permutations, product
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

from cpe.generative.equipment import inspect, passes


ROOT = Path(__file__).resolve().parent / "records/e54"
MODES = ("wide", "prospective")


def reference(scans):
    """Reading backward, match each pending void to the nearest earlier item."""
    pending = Counter()
    kept = []
    for scan in reversed(scans):
        code = scan.strip()
        if not code:
            continue
        if code.startswith("-"):
            pending[code[1:]] += 1
        elif pending[code]:
            pending[code] -= 1
        else:
            kept.append(code)
    return kept[::-1]


def cases():
    # 341 streams per group, including empty, unmatched voids and A B A -A.
    for size in range(5):
        for stream in product(("A", "B", "-A", "-B"), repeat=size):
            scans = list(stream)
            expected = reference(scans)
            yield "short", dict(args=[scans], expected=expected)
            padded = ["", "\t "]
            for scan in scans:
                padded.extend([" \t" + scan + "\n ", "\u3000"])
            yield "padding_and_blanks", dict(args=[padded], expected=expected)

    # 240 streams with nonadjacent duplicates. The other survivors expose
    # removal of the oldest copy or regrouping of the receipt by code.
    for a, b, c in permutations("ABC"):
        for size in range(4):
            for suffix in product(("-A", "-B", "-C"), repeat=size):
                scans = [a, b, a, c, a, *suffix]
                yield "ordering", dict(args=[scans], expected=reference(scans))

    # 320 triples. Case, leading zeroes, internal hyphens and prefixes matter.
    for a, b in (("A1", "a1"), ("0", "00"), ("R-2", "R2"),
                 ("A-B", "A-B-1"), ("K7", "K70")):
        for stream in product((a, b, "-" + a, "-" + b), repeat=3):
            scans = list(stream)
            yield "exact_codes", dict(args=[scans], expected=reference(scans))


def measure(source, groups, tests):
    row = dict(checked=0, checked_by_group={}, failed=0, failed_by_group={},
               first_counterexample=None)
    if source is None:
        return dict(row, verdict="NoCandidate")
    row["source_sha256"] = sha256(source.encode()).hexdigest()
    functions = [dict(name="receipt", args=["scans"], uses=[], tests=tests)]
    try:
        result = inspect(source, functions, observe=True)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return dict(row, verdict="Inconclusive", reason=type(exc).__name__)
    if passes(result, functions):
        return dict(row, verdict="Pass", checked=len(tests), checked_by_group=Counter(groups))
    if type(result) is not dict or result.get("verdict") != "Fail":
        errors = result.get("errors") if type(result) is dict else None
        return dict(row, verdict="Inconclusive", reason=errors or "invalid worker result")

    checked, failures = result.get("checked"), result.get("failures", [])
    if checked == 0 and not failures and result.get("errors"):
        # Syntax or contract rejection before the first call.
        return dict(row, verdict="Fail", reason=result["errors"])
    if (type(checked) is not int or not 0 < checked <= len(tests)
            or type(failures) is not list or not failures):
        return dict(row, verdict="Inconclusive", reason="incomplete worker failure")
    previous = 0
    for failure in failures:
        if (type(failure) is not list or len(failure) != 2 or type(failure[0]) is not int
                or not previous < failure[0] <= checked or type(failure[1]) is not str):
            return dict(row, verdict="Inconclusive", reason="invalid failure index or detail")
        previous = failure[0]
    index, detail = failures[0]
    return dict(row, verdict="Fail", checked=checked, checked_by_group=Counter(groups[:checked]),
                failed=len(failures), failed_by_group=Counter(groups[i-1] for i, _ in failures),
                first_counterexample=dict(index=index, group=groups[index-1],
                                          **tests[index-1], diagnostic=detail))


def report(root):
    results = json.loads((root / "results.json").read_bytes())
    matrix = list(cases())
    groups, tests = zip(*matrix)
    encoded = json.dumps(matrix, sort_keys=True, separators=(",", ":")).encode()
    rows = {}
    for mode in MODES:
        blob = (root / (mode + ".zip")).read_bytes()
        digest = sha256(blob).hexdigest()
        if digest != results["archives"][mode]:
            raise ValueError("archive checksum mismatch for " + mode)
        with ZipFile(BytesIO(blob)) as archive:
            material = json.loads(archive.read("upgrade/runs/job/g3.json"))["material"]
        source = material["current"] if material else None
        rows[mode] = measure(source, groups, tests)
        rows[mode]["archive_sha256"] = digest
        rows[mode]["delivered"] = bool(results["arms"][mode]["upgrade"]["file"])
    return dict(planned_per_mode=len(tests), planned_by_group=Counter(groups),
                cases_sha256=sha256(encoded).hexdigest(), modes=rows)


if __name__ == "__main__":
    print(json.dumps(report(ROOT), indent=2, sort_keys=True))
