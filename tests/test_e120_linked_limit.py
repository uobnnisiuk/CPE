from pathlib import Path
import subprocess
import sys
import unittest

from cpe.plant import encode
from cpe.studio import linked_worker, scaffold
from exam_studio import evaluate


def specs(*inputs):
    return [dict(name="count", args=["xs"], uses=[],
                 tests=[dict(args=[xs], expected=1) for xs in inputs])]


LIMIT = dict(verdict="Inconclusive", checked=0, errors=["candidate instruction limit"])


class LinkedLimit(unittest.TestCase):
    def test_pure_loop_in_helper_discards_partial_results(self):
        source = ("def count(xs): return part_1(xs) if xs else 1\n"
                  "def part_1(xs):\n    while True: pass")
        cases = specs([], [1], [])
        self.assertEqual(linked_worker.inspect(source, cases), LIMIT)
        observed = linked_worker.inspect(source, cases, observe=True)
        self.assertEqual(observed.pop("layout")["count"]["uses"], ["part_1"])
        self.assertEqual(observed, LIMIT)
        self.assertEqual(scaffold.witnessed(cases[0], observed), [])
        self.assertIsNone(linked_worker.sample(source, dict(names=["count"], probes=[[], [1]])))

    def test_growth_reaches_same_limit(self):
        source = "def count(xs):\n    out = []\n    while True: out.append(0)"
        for _ in range(3):
            self.assertEqual(linked_worker.inspect(source, specs([])), LIMIT)

    def test_finite_nested_code_can_also_exceed_limit(self):
        # Both would return the expected value. A limit is no proof of a loop.
        for terms in ("(1 for x in range(1000000))", "map(lambda x: 1, range(1000000))"):
            source = f"def count(xs): return sum({terms}) // 1000000"
            self.assertEqual(linked_worker.inspect(source, specs([])), LIMIT)

    def test_shared_across_cases_but_not_children(self):
        source = "def count(xs):\n    for i in range(80000): pass\n    return 1"
        self.assertEqual(linked_worker.inspect(source, specs(*([[]]*10))), LIMIT)
        self.assertEqual(linked_worker.inspect(source, specs([])),
                         dict(verdict="Pass", checked=1, errors=[]))

    def test_original_rejections_and_short_circuit(self):
        cases = specs([], [1])
        for source in ("def count(xs): return True", "def count(xs): return 1//0",
                       "def count(xs): xs.append(2); return 1",
                       "def count(xs): return count(xs)", "import os"):
            self.assertEqual(linked_worker.inspect(source, cases)["verdict"], "Fail")
        source = "def count(xs):\n    while xs: pass\n    return 0"
        strict = linked_worker.inspect(source, cases)
        self.assertEqual((strict["verdict"], strict["checked"]), ("Fail", 1))
        observed = linked_worker.inspect(source, cases, observe=True)
        observed.pop("layout")
        self.assertEqual(observed, LIMIT)

    def test_exam_redacts_and_never_accepts_partial_work(self):
        entry = dict(name="count", purpose="one", tests=specs([])[0]["tests"])
        order = dict(kind="library", linkage="dag/1", api=[entry])
        tests = dict(count=specs(*[[i] for i in range(5)])[0]["tests"])
        source = "def count(xs):\n    while xs: pass\n    return 1"
        self.assertEqual(evaluate(order, source, tests),
                         dict(verdict="Inconclusive", checked=0, errors=["worker"]))

    def test_monitor_setup_failure_aborts_child(self):
        # Simulate an unavailable monitoring slot in an actual isolated child.
        script = ("import runpy, sys\nsys.monitoring.use_tool_id(3, 'occupied')\n"
                  "runpy.run_path(sys.argv[1], run_name='__main__')")
        job = dict(source="def count(xs): return 1", functions=specs([]), observe=False)
        proc = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", script,
                               Path(linked_worker.__file__).resolve()], env={}, cwd="/",
                              input=encode(job), capture_output=True, timeout=3)
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (1, b"", b""))
