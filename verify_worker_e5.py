"""Compare E5 inspection and diagnostics with the pinned E4 worker on public probes."""
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

if sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from cpe.generative import equipment, software
from grade_e5 import load_grader


@dataclass(frozen=True)
class Probe:
    name: str
    functions: list
    code: str
    verdict: str
    failed: tuple = ()       # One-based positions across all functions, in test order.
    stop: int | None = None  # Mutation ends observation immediately.


def probes():
    flags = dict(name="flags", args=["nums"], uses=[], spec="Mark nonnegative entries.",
                 tests=[dict(args=[xs], expected=ys) for xs, ys in [
                     ([], []), ([0], [True]), ([-2, 3], [False, True]),
                     ([0, -2, 0], [True, False, True]), ([5], [True])]])
    head = "def flags(nums):\n"
    correct = head + "    return [n >= 0 for n in nums]"
    yield Probe("list", [flags], correct, "Pass")
    yield Probe("boundary", [flags], head + "    return [n > 0 for n in nums]", "Fail", (2, 4))
    yield Probe("nested type", [flags], head + "    return [int(n >= 0) for n in nums]",
                "Fail", (2, 3, 4, 5))
    yield Probe("container", [flags], head + "    return tuple(n >= 0 for n in nums)",
                "Fail", (1, 2, 3, 4, 5))
    yield Probe("mutation", [flags], head + "    nums.clear()\n    return []", "Fail", (2,), 2)
    yield Probe("mutation after mismatch", [flags],
                head + "    nums.sort()\n    return [n > 0 for n in nums]", "Fail", (2, 4), 4)
    yield Probe("wrong parameter", [flags], "def flags(values): return []", "Fail")
    yield Probe("extra definition", [flags], correct + "\ndef spare(): return 0", "Fail")
    yield Probe("syntax", [flags], head + "    return [", "Fail")
    yield Probe("forbidden import", [flags], head + "    import math\n    return []", "Fail")
    yield Probe("forbidden output", [flags], head + "    print(nums)\n    return []", "Fail")
    malformed = dict(flags, tests=[dict(args=[], expected=[])])
    yield Probe("wrong input arity", [malformed], correct, "Inconclusive")

    words = [dict(name="last", args=["text"], uses=[], spec="Last word or empty string.",
                  tests=[dict(args=[s], expected=v) for s, v in [
                      ("blue", "blue"), ("", ""), ("red sand", "sand"), ("  ", ""), ("a a", "a")]])]
    yield Probe("exceptions and mismatch", words, "def last(text): return text.split()[0]",
                "Fail", (2, 3, 4))
    yield Probe("text", words, "def last(text): return (text.split() or [''])[-1]", "Pass")

    helper = dict(name="eligible", args=["x"], uses=[], spec="Check nonnegative integer.",
                  tests=[dict(args=[n], expected=v) for n, v in [(-1, False), (0, True), (2, True)]])
    pair = [helper, dict(flags, uses=["eligible"])]
    prefix = "def eligible(x): return x >= 0\n"
    child = head + "    return [eligible(n) for n in nums]"
    yield Probe("omitted dependency", pair, prefix + correct, "Fail")
    yield Probe("undeclared dependency", [helper, flags], prefix + child, "Fail")
    yield Probe("parent and child failures", pair, "def eligible(x): return x > 0\n" + child,
                "Fail", (2, 5, 7))
    yield Probe("dependency", pair, prefix + child, "Pass")


def verify(grader, probe):
    source, functions = probe.code, probe.functions
    keys = [f"{f['name']}/{i}" for f in functions for i in range(len(f["tests"]))]
    first = probe.failed[0] if probe.failed else len(keys) if probe.verdict == "Pass" else 0
    expected = probe.verdict, first

    def check(ok, stage):
        if not ok:
            raise AssertionError(f"{probe.name} ({stage})")

    check(grader.check(source.encode(), functions) == expected, "E4 verdict and count")
    # E4 check discards error text. Read it separately from the same archived worker.
    raw = subprocess.run([sys.executable, "-I", "-B", grader.WORKER],
                         input=json.dumps(dict(source=source, functions=functions)).encode(),
                         capture_output=True, timeout=6, cwd="/", env={}, check=True)
    original = json.loads(raw.stdout)
    plain = equipment.inspect(source, functions)
    observed = equipment.diagnose(source, functions)
    check(plain == original and (plain["verdict"], plain["checked"]) == expected, "default")
    check(observed["verdict"] == probe.verdict and observed["errors"] == original["errors"],
          "first error")
    for result in (plain, observed):
        check(equipment.passes(result, functions) is (probe.verdict == "Pass"), "pass criteria")
    if not probe.failed:
        check(observed == original, "no dynamic failures")
    else:
        failures = observed["failures"]
        check([i for i, _ in failures] == list(probe.failed) and
              failures[0][1] == original["errors"][0], "failure positions")
        check(observed["checked"] == (probe.stop or len(keys)), "diagnostic coverage")
        if probe.stop:
            check(failures[-1][1].endswith(" modified input arguments"), "mutation stop")

    if probe.verdict != "Inconclusive":
        # A partial run must leave later checks absent, even after a previous full run.
        vector = software.observe(observed, functions, source)
        checks = {"structure": "Pass" if first else "Fail"}
        for i, key in enumerate(keys[:observed["checked"]], 1):
            checks[key] = "Fail" if i in probe.failed else "Pass"
        check(vector["checks"] == checks, "fresh check vector")
        check([f["id"] for f in vector["failures"]] ==
              [key for key, value in checks.items() if value == "Fail"], "observed failures")


def main():
    counts = Counter()
    with TemporaryDirectory() as tmp:
        grader = load_grader(Path(tmp))
        for probe in probes():
            verify(grader, probe)
            counts[probe.verdict] += 1
    print("PASS", counts.total(), "probes", *(f"{k}={counts[k]}" for k in ("Pass", "Fail", "Inconclusive")))


if __name__ == "__main__":
    main()
