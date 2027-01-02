"""One diagnostic run of the accepted choice on the frozen 3.12 test suite."""
import json
from pathlib import Path
import sys
import time
import unittest
from hashlib import sha256


def cases(suite):
    for t in suite:
        if isinstance(t,unittest.TestSuite):
            yield from cases(t)
        else:
            yield t


def module(test):
    return type(test).__module__


def run(inspection):
    if sys.version_info[:2] != (3,12) or type(inspection) is not dict or inspection.get("part") not in range(4):
        raise ValueError("expected one accepted selection and Python 3.12")
    tests = list(cases(unittest.defaultTestLoader.discover("tests")))
    if len(tests)!=1312 or len({t.id() for t in tests})!=len(tests):
        raise ValueError("suite changed")
    subset = list(dict.fromkeys(map(module, tests)))[inspection["part"]::4]
    totals = {mod:dict(tests=0, ns=0) for mod in subset}
    targets = [t for t in tests if module(t) in totals]
    ids = sha256("\n".join(t.id() for t in targets).encode()).hexdigest()

    class Timed(unittest.TextTestResult):
        def startTest(self, test):
            super().startTest(test)
            self.begin = time.monotonic_ns()

        def stopTest(self, test):
            ns = time.monotonic_ns() - self.begin
            row = totals[module(test)]
            row["ns"] += ns
            row["tests"] += 1
            super().stopTest(test)

    start = time.monotonic_ns()
    result = unittest.TextTestRunner(resultclass=Timed).run(unittest.TestSuite(targets))
    elapsed = time.monotonic_ns() - start
    if not result.wasSuccessful() or result.testsRun!=len(targets):
        raise ValueError("incomplete profile")
    return dict(inspection=inspection, modules=totals, ids=ids, total_ns=elapsed,
                interpreter=sys.version.split()[0], tests=result.testsRun, skipped=len(result.skipped))


if __name__ == "__main__":
    value = json.loads(Path(sys.argv[1]).read_text())["inspection"]
    result = run(value)
    with Path(sys.argv[2]).open("x") as out:
        json.dump(result,out,indent=2,sort_keys=True)
        out.write("\n")
