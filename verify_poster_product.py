"""Offline E57 diagnostic. Run python3 verify_poster_product.py after grading.

Check both archived drafts, including withheld work. Assume lists of printable
ASCII bookings with at most one leading marker. Cases overlap in behavior and
are not independent trials. A mutation stops the worker at the offending call.
"""
from collections import Counter
from io import BytesIO
from itertools import product
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

from bench_playbook import label
from cpe.generative.equipment import inspect, passes
from cpe.plant import Halt, decode, digest, read, require, version
from cpe.studio.work import content


ROOT = Path(__file__).resolve().parent / "records/e57"
ORDER = Path(__file__).resolve().parent / "examples/e57/maint.json"
PHASES = ("first", "current")


def reference(bookings):
    """Rank distinct keys by flag presence and first position in the full feed."""
    entries = [entry.strip(" ") for entry in bookings]
    names = [entry.removeprefix("*").lstrip(" ") for entry in entries]
    keys = [name.lower() for name in names]
    featured = {key for key, entry in zip(keys, entries) if entry.startswith("*")}
    ranked = sorted(set(keys) - {""}, key=lambda key: (key not in featured, keys.index(key)))
    return [names[keys.index(key)] for key in ranked[:4]]


def inputs():
    for size in range(5):
        for stream in product(range(4), repeat=size):
            yield "flags", [("Z", "*z", "A", "*a")[i] for i in stream]
            padded = [("  A B  ", " *  a b ", " A  B ", "* a  b")[i] for i in stream]
            yield "spaces", ["", "   ", "*", *padded, "   *   "]

    for a, b in (("AB", "A*B"), ("CD", "CD*"), ("EF*", "EF**"), ("G*H", "G * H")):
        for stream in product((a, b, a.lower(), "* " + a.lower(), "*" + b.lower()), repeat=3):
            yield "literal_stars", list(stream)

    # Ordinary, featured at first sight, or promoted by a duplicate. Reverse
    # the promotions to distinguish first booking order from flag arrival.
    for size in (4, 5, 6):
        for flags in product(range(3), repeat=size):
            acts = list(zip(("ZoE", "A1", "Red", "kiT", "Ox", "Dune"), flags))
            early = ["*" + name if flag == 1 else name for name, flag in acts]
            late = [" * " + name.swapcase() for name, flag in reversed(acts) if flag == 2]
            yield "late_promotion" if late else "limit", early + late


def cases():
    for group, bookings in inputs():
        yield group, dict(args=[bookings], expected=reference(bookings))


def measure(source, groups, tests):
    row = dict(checked=0, failed=0, checked_by_group={}, failed_by_group={},
               first_counterexample=None)
    if source is None:
        return dict(row, verdict="NoCandidate")
    row["source_sha256"] = digest(source.encode())
    functions = [dict(name="poster_names", args=["bookings"], uses=[], tests=tests)]
    try:
        result = inspect(source, functions, observe=True)
    except (Halt, OSError, ValueError, subprocess.SubprocessError) as exc:
        return dict(row, verdict="Inconclusive", reason=type(exc).__name__)
    if passes(result, functions):
        return dict(row, verdict="Pass", checked=len(tests), checked_by_group=Counter(groups), indices=[])
    if type(result) is not dict or result.get("verdict") != "Fail":
        errors = result.get("errors") if type(result) is dict else None
        return dict(row, verdict="Inconclusive", reason=errors or "incomplete worker result")

    checked, failures = result.get("checked"), result.get("failures", [])
    if type(checked) is int and checked == 0 and not failures and result.get("errors"):
        return dict(row, verdict="Fail", reason=result["errors"])
    if (type(checked) is not int or not 0 < checked <= len(tests)
            or type(failures) is not list or not failures):
        return dict(row, verdict="Inconclusive", reason="incomplete worker failure")
    last = 0
    for pair in failures:
        if (type(pair) is not list or len(pair) != 2 or type(pair[0]) is not int
                or not last < pair[0] <= checked or type(pair[1]) is not str):
            return dict(row, verdict="Inconclusive", reason="invalid worker failure")
        last = pair[0]
    index, detail = failures[0]
    return dict(row, verdict="Fail", checked=checked, checked_by_group=Counter(groups[:checked]),
                indices=[i for i, _ in failures],
                failed=len(failures), failed_by_group=Counter(groups[i-1] for i, _ in failures),
                first_counterexample=dict(index=index, group=groups[index-1],
                                          **tests[index-1], diagnostic=detail))


def drafts(root, mode, checksum, order, grades):
    require(label(mode), "invalid arm")
    path = root / (mode + ".zip")
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 32_000_000,
            "invalid archive")
    blob = path.read_bytes()
    require(digest(blob) == checksum, "archive checksum mismatch")
    with ZipFile(BytesIO(blob)) as archive:
        require(len(set(archive.namelist())) == len(archive.infolist())
                and all(f.file_size <= 2_000_000 for f in archive.infolist()), "archive entries")
        ticket = decode(archive.read("maint.json"))
        require(ticket["mode"] == mode and ticket["key"] == "maint"
                and ticket["attachment"] == digest(order) and archive.read("maint/input.json") == order,
                "maintenance order mismatch")
        material = decode(archive.read("maint/runs/job/g3.json"))["material"] or {}
        # A later block can leave just a graded first draft in the event log.
        if not material and "first" in grades:
            for line in archive.read("maint/runs/job/events.jsonl").splitlines():
                event = decode(line)
                row = event["details"]
                if event["event"] == "Inference" and row["node"] == "draft" and row["state"] == "ok":
                    material["first"] = content(row["response"]["text"], decode(order))
                    break
    require(grades.keys() == set(PHASES).intersection(material), "draft coverage mismatch")
    for phase, grade in grades.items():
        source = material[phase]
        require(type(source) is str and 0 < len(source.encode()) <= 16_384
                and digest(source.encode()) == grade["product"], "draft checksum mismatch")
    return {phase: material.get(phase) for phase in PHASES}


def report(root):
    order = read(ORDER)
    results = decode(read(root / "results.json"))
    arms, archives = results["arms"], results["archives"]
    require(1 <= len(arms) <= 16 and arms.keys() == archives.keys(), "arm coverage mismatch")
    groups, tests = zip(*cases())
    rows = {}
    for mode in sorted(arms):
        record = arms[mode]["maint"]
        sources = drafts(root, mode, archives[mode], order, record["grades"])
        rows[mode] = dict(archive_sha256=archives[mode], delivered=bool(record["file"]))
        for phase in PHASES:
            rows[mode][phase] = measure(sources[phase], groups, tests)
        before, after = (rows[mode][phase].pop("indices", None) for phase in PHASES)
        common = min(rows[mode][phase]["checked"] for phase in PHASES)
        transitions = None
        if before is not None and after is not None and common:
            lost = {i for i in set(after)-set(before) if i <= common}
            fixed = {i for i in set(before)-set(after) if i <= common}
            transitions = dict(common=common, lost=len(lost), fixed=len(fixed),
                               lost_by_group=Counter(groups[i-1] for i in lost),
                               fixed_by_group=Counter(groups[i-1] for i in fixed))
        rows[mode]["paired"] = transitions
    verdicts = {}
    for phase in PHASES:
        counts = Counter(Pass=0, Fail=0, Inconclusive=0, NoCandidate=0)
        counts.update(row[phase]["verdict"] for row in rows.values())
        verdicts[phase] = counts
    return dict(order_sha256=digest(order), planned_per_draft=len(tests),
                planned_by_group=Counter(groups), cases_sha256=version(list(zip(groups, tests))),
                verdicts=verdicts, modes=rows)


if __name__ == "__main__":
    print(json.dumps(report(ROOT), indent=2, sort_keys=True))
