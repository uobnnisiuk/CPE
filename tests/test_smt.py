"""Synthetic constraints passed to the isolated, installation-owned solver."""
from pathlib import Path
import subprocess
import sys
from unittest import TestCase
from unittest.mock import patch

from cpe.plant import decode
from cpe.resources import Bank
from cpe.studio import smt


class SMTTests(TestCase):
    def test_integer_boolean_and_comments(self):
        query = """
        ; 注記 (reset)
        (set-logic QF_LIA)
        (declare-const fee Int)
        (declare-const use_fee Bool)
        (assert (= (+ (* 3 fee) (ite use_fee 1 0)) (- 8))) ; signed result
        (check-sat)
        (get-model)
        """
        result = smt.DEVICE.run(query)
        self.assertEqual(result["status"], "sat", result)
        self.assertTrue(result["engine"].startswith("Z3 "))
        self.assertEqual(result["model"], {"fee": -3, "use_fee": True})
        self.assertIs(result["model"]["use_fee"], True)
        self.assertIs(result["unique"], True)
        self.assertEqual(result["executions"], 2)
        self.assertNotIn("alternative", result)
        self.assertNotIn("verdict", result)

    def test_second_assignment_is_distinct_and_repeatable(self):
        query = """(declare-const a Int)(declare-const b Int)
                   (assert (and (>= a 0) (>= b 0) (= (+ a b) 1) (distinct a b)))"""
        result = smt.run(query)
        self.assertEqual(result, smt.run(query))
        self.assertIs(result["unique"], False)
        self.assertCountEqual([result["model"], result["alternative"]],
                              [{"a": 1, "b": 0}, {"a": 0, "b": 1}])

    def test_model_completion_covers_unused_variables(self):
        result = smt.run("(declare-const x Int)(declare-const spare Bool)(assert (= x 2))")
        self.assertIs(result["unique"], False)
        self.assertCountEqual([result["model"], result["alternative"]],
                              [{"x": 2, "spare": True}, {"x": 2, "spare": False}])
        self.assertEqual(smt.run("(assert true)")["model"], {})

    def test_unsat_and_overflow_have_no_model(self):
        unsat = "(declare-const x Int)(assert (= (* 2 x) 7))"
        big = "9" * 30
        overflow = f"(declare-const x Int)(assert (= x (* {big} {big} {big})))"
        for query, status in ((unsat, "unsat"), (overflow, "unknown")):
            result = smt.run(query)
            self.assertEqual(result["status"], status, result)
            self.assertEqual(result["executions"], 1)
            self.assertNotIn("model", result)
            self.assertNotIn("unique", result)
            if status == "unknown":
                self.assertIn("64 digits", result["reason"])

    def test_invalid_commands_sorts_and_expressions(self):
        for bad in ('(include "other.smt2")', '(set-option :regular-output-channel "output")',
                    "(set-logic QF_NIA)", "(declare-const x Real)", "(push)", "(exit)",
                    "(reset)", "(check-sat)", "(assert true))", "(assert (+ 2 3))",
                    "(assert (= true 1))", "(assert (= unknown 2))", "(assert",
                    "(declare-const a Int)(declare-const a Bool)",
                    "(declare-const x Int)(assert (= (* x x) 1))",
                    "(declare-const div Int)(assert (= (div 1 0) 3))",
                    "(assert (forall ((x Int)) true))", "(" * 49 + ")" * 49,
                    "".join(f"(declare-const x{i} Int)" for i in range(129))):
            with self.subTest(bad=bad[:80]):
                result = smt.run(bad + "\n(assert true)")
                self.assertEqual(result["status"], "invalid", result)
                self.assertEqual(result["executions"], 0)
                self.assertNotIn("model", result)
                self.assertTrue(0 < len(result["reason"]) <= 160)

    def test_device_and_preflight_bounds(self):
        d = smt.DEVICE
        bank = Bank([d])
        self.assertEqual(bank.eligible(d.spec, "L1", 1), (d.identity,))
        self.assertEqual(d.roles, {"L1"})
        self.assertFalse(bank.eligible(d.spec, "L1", 0))
        self.assertEqual(d.spec.domain, "production")
        with patch.object(smt.subprocess, "run") as launch:
            for bad in (None, b"foo", "  ", "\ud800", ";<|", "(assert true)\x00", "é"*17000):
                self.assertEqual(smt.run(bad)["status"], "invalid")
            launch.assert_not_called()

    def test_worker_failure_is_not_a_solver_decision(self):
        for problem in (OSError(), subprocess.TimeoutExpired("worker", 3)):
            with patch.object(smt.subprocess, "run", side_effect=problem) as launch:
                self.assertEqual(smt.run("(assert false)")["status"], "unavailable")
                args, opts = launch.call_args
                self.assertEqual(args[0][1:4], ["-I", "-S", "-B"])
                self.assertEqual((opts["cwd"], opts["env"], opts["close_fds"]), ("/", {}, True))
                self.assertEqual(opts["timeout"], 3)

    def test_worker_requires_isolation(self):
        worker = Path(smt.__file__).resolve().with_name("smt_worker.py")
        proc = subprocess.run([sys.executable, "-B", "-S", worker], env={}, cwd="/",
                              input=b"(assert true)", capture_output=True, timeout=3)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, b"")

    def test_real_filter_denies_file_access_before_solving(self):
        worker = Path(smt.__file__).resolve().with_name("smt_worker.py")
        probe = """
import os, runpy, sys
sys.path.insert(0, sys.argv[2])
from cpe.generative import worker
isolate = worker.isolate
def verify():
    isolate()
    try:
        os.open('/', os.O_RDONLY)
    except PermissionError:
        os.write(1, b'denied\\n')
    else:
        raise SystemExit(2)
worker.isolate = verify
runpy.run_path(sys.argv[1], run_name='__main__')
"""
        proc = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", probe, worker,
                               worker.parents[2]], env={}, cwd="/", input=b"(assert false)",
                              capture_output=True, timeout=3, check=True)
        marker, observation = proc.stdout.split(b"\n", 1)
        self.assertEqual(marker, b"denied")
        self.assertEqual(decode(observation)["status"], "unsat")
