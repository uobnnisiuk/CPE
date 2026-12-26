"""Offline prospective checks. Never emit test data or issue/update receipts."""
import argparse
from io import BytesIO
from pathlib import Path
import sys
from time import monotonic_ns
from zipfile import ZipFile

from cpe.generative.equipment import passes
from cpe.plant import decode, digest, encode, read, require
from cpe.studio import linked_worker, scaffold
from exam_studio import evaluate
from studio_evidence import snapshot


# All passing linked trials in these series, and every E116 trial.
TRIALS = dict(e101=2, e103=2, e105=1, e106=1, e107=2, e116=5)
REPEATS = 5


def drafts(series, exams):
    root, examples = Path("records")/series, Path("examples")/series
    record = decode(read(root/"results.json"))
    coverage = decode(read(root/"coverage.json"))
    pins = decode(read(examples/"criteria.json"))
    require(pins == record["criteria"], "criteria mismatch")
    for mode, orders in record["arms"].items():
        blob = read(root/(mode+".zip"))
        require(digest(blob) == record["archives"][mode], "archive mismatch")
        with ZipFile(BytesIO(blob)) as archive:
            for key, row in orders.items():
                raw = archive.read(key+"/input.json")
                require(raw == read(examples/(key+".json")), "order mismatch")
                order = decode(raw)
                require(order["linkage"] == "dag/1", "contract mismatch")
                material = decode(archive.read(key+"/runs/job/g3.json"))["material"]
                for trial in (material or {}).get("attempts", []):
                    n = trial["number"]
                    grade = row["grades"]["trial"+str(n)]
                    if series != "e116" and not grade["passed"]:
                        continue
                    require(digest(trial["text"].encode()) == grade["product"], "draft mismatch")
                    tests = None
                    if exams:
                        name = key+".exam.json"
                        sealed = snapshot(exams/series/"exam", {name: pins[name]})
                        tests = decode(sealed[name])
                    label = f"{series}/{mode}/{key}/{n}"
                    yield label, order, trial, grade, coverage[mode][key][n-1], tests


def outcome(raw):
    # Explicit allowlist. Raw worker errors may contain private examples.
    return dict(verdict=raw["verdict"], checked=raw["checked"],
                limit=raw["errors"] == [linked_worker.LIMIT_REASON])


def counts(observed, index, group):
    passed = set(scaffold.witnessed(dict(tests=index), observed))
    failed = {i for i, _ in observed.get("failures", [])}
    pool = {i for i, label in enumerate(index, 1) if label == group}
    return dict(total=len(pool), passed=len(pool & passed), failed=len(pool & failed),
                unknown=len(pool - passed - failed))


def check(label, order, trial, grade, coverage, tests, times):
    specs, index = [], []
    for entry in order["api"]:
        name, cases = entry["name"], entry["tests"]
        extra = tests[name] if tests is not None else []
        specs.append(dict(name=name, args=["xs"], uses=[], tests=cases+extra))
        index.extend(["public"]*len(cases)+["held"]*len(extra))

    initial = label.startswith("e116/") and trial["number"] == 1
    source = trial["text"]
    repeats = []
    for _ in range(REPEATS):
        start = monotonic_ns()
        strict = linked_worker.inspect(source, specs)
        middle = monotonic_ns()
        observed = linked_worker.inspect(source, specs, observe=True)
        end = monotonic_ns()
        times.extend([middle-start, end-middle])
        exam = None
        if tests is not None:
            exam = evaluate(order, source, tests)
            times.append(monotonic_ns()-end)
        repeats.append((strict, observed, exam))

    strict, observed, exam = repeats[0]
    first = encode(repeats[0])
    stable = sum(encode(row) == first for row in repeats)
    expected = grade["technical"] if tests is not None else trial["screen"]
    summary = dict(product=grade["product"], identical=stable,
                   strict=outcome(strict), observed=outcome(observed))
    ok = (stable == REPEATS and strict["verdict"] == observed["verdict"] == expected["verdict"]
          and passes(strict, specs) == grade["passed"]
          and summary["strict"]["limit"] == summary["observed"]["limit"] == initial)
    if tests is not None:
        summary["exam_exact"] = exam == grade["technical"]
        ok &= (summary["exam_exact"] and strict["checked"] == exam["checked"]
               and (exam["verdict"] == "Pass") == grade["passed"])
    else:
        # The new stop reason and validated static layout are intentional.
        summary["screen_exact"] = observed == trial["screen"]
        ok &= summary["screen_exact"] == (not initial)
    for group in (["public", "held"] if tests is not None else ["public"]):
        summary[group] = counts(observed, index, group)
        ok &= all(coverage[group][k] == v for k, v in summary[group].items())
    if initial:
        ok &= (trial["screen"] == dict(verdict="Inconclusive", checked=0, errors=["worker unavailable"])
               and strict["checked"] == observed["checked"] == 0 and not observed.get("failures")
               and set(observed.get("layout", {})) >= {e["name"] for e in order["api"]})
    elif strict["verdict"] == "Fail":
        ok &= observed.get("failures", [None])[0] == [strict["checked"], strict["errors"][0]]
    summary["consistent"] = ok
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exams", type=Path, help="also include sealed tests in SERIES/exam")
    parser.add_argument("--timing", action="store_true", help="aggregate durations on stderr")
    args = parser.parse_args()
    rows, times = {}, []
    for series, size in TRIALS.items():
        jobs = list(drafts(series, args.exams))
        require(len(jobs) == size, "trial count")
        for job in jobs:
            require(job[0] not in rows, "duplicate trial")
            rows[job[0]] = check(*job, times)
    result = dict(instruction_limit=linked_worker.INSTRUCTION_LIMIT, repeats=REPEATS,
                  worker=digest(read(Path(linked_worker.__file__))), children=len(times),
                  sealed=args.exams is not None, trials=rows)
    sys.stdout.buffer.write(encode(result))
    if args.timing:
        timing = dict(python=sys.version.split()[0], children=len(times), total_ns=sum(times),
                      max_ns=max(times), min_ns=min(times))
        sys.stderr.buffer.write(encode(timing))
    return int(not all(row["consistent"] for row in rows.values()))


if __name__ == "__main__":
    sys.exit(main())
