"""E221 post-run diagnostic. No new inference, acceptance or product selection.

Compare each generated expectation independently with the public-rules model
and with the actual E220 products. On a faulty output, a different *wrong*
expectation is an alarm, but it gives no valid correction. Count it separately.
"""
from collections import Counter
from itertools import batched, product
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import differential
from study_states221 import ACTIONS, BOUND, NAMES, measure, public_words, rename, reports


API = NAMES[0]
PRODUCTS = ("b2", "b3")


def suites(public):
    # One of the 12 swap probes is itself a G1 case. Exclude it from evaluation.
    swaps = decode(read(Path("records/e220/swap.json")))["contrasts"]
    fresh = {}
    for swap in swaps:
        i, j = swap["pair"]
        permutation = tuple({i: j, j: i}.get(k, k) for k in (1, 2, 3))
        for original, xs in zip(public, swap["inputs"], strict=True):
            require(tuple(xs) == tuple(rename(a, permutation) for a in original), "swap drift")
            require(reports(original)[0] == reports(xs)[0], "swap changed reference")
            if tuple(xs) not in public:
                fresh[tuple(xs)] = original
    groups = dict(through_two=[xs for n in range(3) for xs in product(ACTIONS, repeat=n)],
                  length_three=list(product(ACTIONS, repeat=3)),
                  boundaries=[(1, 0, 0, 0), (1, 1) + (0,) * 5, (1, 1, 1) + (0,) * 5,
                              (1,) * BOUND],
                  fresh_swaps=list(fresh))
    words = [xs for group in groups.values() for xs in group]
    require(len(words) == len(set(words)) and not set(public).intersection(words), "overlap")
    return groups, fresh


def products(words):
    trials = decode(read(Path("records/e220/clock.json")))["trials"]
    info, actual = {}, {}
    for component, key in enumerate(PRODUCTS):
        source = trials[key]["changes"]["after"]["combined"]["text"]
        stats, rows = measure(source, words, component)
        require((stats, rows) == measure(source, words, component), "unstable product")
        info[key] = dict(source=version(source), workers=2 * stats["workers"],
                         api_calls=2 * stats["api_calls"],
                         different_from_hypothesis=stats["probes_differing_from_hypothesis"])
        actual[key] = {xs: row[API] for xs, row in rows.items()}
    return info, actual


def predict(source, words):
    """Same repeated child protocol as differential.contrast, with fixed legal probes."""
    observations = {}
    workers = 0
    for batch in batched(words, 16):
        spec = dict(name=API, args=["xs"], uses=[], probes=batch)
        one, two = [differential._observe(source, spec) for _ in range(2)]
        workers += 2
        rows, error = one
        if encode(one) != encode(two):
            error = "inconsistent observations"
        if error:
            rows = [dict(error=error)] * len(batch)
        observations.update(zip(batch, rows, strict=True))
    return workers, observations


def calibration(session, expected):
    """Recompute the gate solely from the archived, withheld G1 observations."""
    checks = session["checks"]
    matches = failures = executions = 0
    for check, value in zip(checks, expected.values(), strict=True):
        outcome = check["outcome"]
        match = outcome["ok"] and encode(outcome["value"]) == encode(value)
        require(match is check["match"], "calibration drift")
        matches += match
        failures += not outcome["ok"]
        executions += outcome["executions"]
    return dict(matches=matches, failures=failures, workers=executions,
                retained=matches == len(expected))


def symmetry(session, public, swaps, predictions):
    """Does the generated function respect relabelling even when G1 says it is wrong?"""
    checks = dict(zip(public, session["checks"], strict=True))
    counts = Counter(unavailable=0, changed=0, invariant_correct=0, invariant_wrong=0)
    for xs, original in swaps.items():
        check, after = checks[original], predictions[xs]
        before = check["outcome"]
        if not before["ok"] or "error" in after:
            counts["unavailable"] += 1
        elif encode(before["value"]) != encode(after["value"]):
            counts["changed"] += 1
        else:
            counts["invariant_correct" if check["match"] else "invariant_wrong"] += 1
    return counts


def score(words, expected, actual, predictions, first):
    def witness(event, xs, **values):
        if event not in first or len(xs) < len(first[event]["xs"]):
            first[event] = dict(xs=xs, **values)

    counts = Counter(tested=len(words), unavailable=0, wrong_reference=0)
    for xs in words:
        row = predictions[xs]
        if "error" in row:
            counts["unavailable"] += 1
            witness("unavailable", xs, error=row["error"])
            continue
        truth, guess = encode(expected[xs]), encode(row["value"])
        if truth != guess:
            counts["wrong_reference"] += 1
            witness("wrong_reference", xs, expected=expected[xs], guess=row["value"])
        for key in PRODUCTS:
            seen = encode(actual[key][xs])
            if seen == truth:
                result = "agreement" if guess == truth else "false_alarm"
            elif guess == truth:
                result = "detection"
            else:
                result = "miss" if guess == seen else "both_wrong_different"
            event = key + "_" + result
            counts[event] += 1
            if result != "agreement":
                witness(event, xs, expected=expected[xs], guess=row["value"], observed=actual[key][xs])
    return counts


def collect(sessions):
    order = decode(read(Path("examples/e220/q1.json")))
    public = public_words()
    require(order["api"][0]["name"] == API and len(public) == 4, "G1 contract")
    gate = {xs: reports(xs)[0][API] for xs in public}
    groups, swaps = suites(public)
    words = [xs for group in groups.values() for xs in group]
    expected = {xs: reports(xs)[0][API] for xs in words}
    info, actual = products(words)
    runs = {}
    totals = {mode: {name: Counter() for name in groups} for mode in ("raw", "calibrated")}
    for label, session in sorted(sessions.items()):
        require(session["order"] == version(order), "wrong order")
        g1 = calibration(session, gate)
        workers, predictions = predict(session["spec"], words)
        first, scores = {}, {}
        for name, group in groups.items():
            counts = scores[name] = score(group, expected, actual, predictions, first)
            totals["raw"][name].update(counts)
            if g1["retained"]:
                totals["calibrated"][name].update(counts)
        runs[label] = dict(scores, source=version(session["spec"]), g1=g1, workers=workers,
                           symmetry=symmetry(session, public, swaps, predictions),
                           errors=Counter(r["error"] for r in predictions.values() if "error" in r),
                           first=first)
    suites_info = {name: dict(probes=len(group), minutes=sum(map(len, group)),
                              faulty={k: sum(actual[k][xs] != expected[xs] for xs in group)
                                      for k in PRODUCTS})
                   for name, group in groups.items()}
    return dict(order=version(order), api=API, products=info, suites=suites_info,
                runs=runs, totals=totals, retained=[k for k, r in runs.items() if r["g1"]["retained"]])


if __name__ == "__main__":
    path, = sys.argv[1:]
    sessions = decode(read(Path(path)))
    require(set(sessions) == {model + arm for model in ("base71", "base83", "large71")
                              for arm in "AB"}, "incomplete comparison")
    sys.stdout.buffer.write(encode(collect(sessions)))
