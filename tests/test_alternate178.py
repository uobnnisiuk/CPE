"""The fallback changes Z3 initialization, not its input, role or sandbox."""
from pathlib import Path
import subprocess
import sys
from unittest import TestCase
from unittest.mock import patch

from cpe.plant import decode
from cpe.studio import alternate178, smt, smt_worker


class AlternateTests(TestCase):
    def test_same_constraints_and_blocking_clause(self):
        script = """(set-logic QF_LIA)
        (declare-const x Int)(declare-const b Bool)
        (assert (= (+ (* 3 x) (ite b 1 0)) (- 8))) ; (reset)
        (check-sat)(get-model)"""
        reply = alternate178.run(script)
        self.assertEqual(reply, smt.run(script))
        self.assertEqual(reply["model"], dict(x=-3, b=True))
        self.assertIs(reply["unique"], True)
        self.assertEqual(reply["executions"], 2)
        other = alternate178.run("(declare-const a Int)(declare-const b Bool)(assert (= a 2))")
        self.assertIs(other["unique"], False)
        self.assertCountEqual([other["model"], other["alternative"]],
                              [dict(a=2, b=False), dict(a=2, b=True)])

    def test_bad_inputs_and_unsatisfiable_formulas_are_distinct(self):
        self.assertEqual(alternate178.run("(declare-const a Int)(assert (= (* 2 a) 7))")["status"],
                         "unsat")
        for source in ("(set-option :rlimit 0)(assert true)", "(assert (= (f 2) 1))",
                       "(declare-const x Int)(assert (= (* x x) 2))", "(assert (= 1 true))"):
            with self.subTest(source=source):
                result = alternate178.run(source)
                self.assertEqual((result["status"], result["executions"]), ("invalid", 0))
                self.assertNotIn("model", result)

    def test_old_contract_and_input_bounds(self):
        with patch.object(smt.subprocess, "run") as launch:
            self.assertEqual(smt.run("(assert true)", "warm-simple")["status"], "invalid")
            for bad in (None, b"foo", "  ", "\ud800", ";<|", "(assert true)\x00", "é"*17000):
                self.assertEqual(alternate178.run(bad)["status"], "invalid")
            launch.assert_not_called()

    def test_one_fixed_call_with_original_bytes(self):
        source = "; comment\n(assert (= 1 1))\n"
        with patch.object(smt.subprocess, "run", side_effect=subprocess.TimeoutExpired("worker", 3)) as call:
            self.assertEqual(alternate178.run(source)["status"], "unavailable")
            self.assertEqual(call.call_count, 1)
            args, kw = call.call_args
            self.assertEqual(args[0][1:4], ["-I", "-S", "-B"])
            self.assertEqual(args[0][-1], "warm-simple")
            self.assertEqual((kw["cwd"], kw["env"], kw["close_fds"], kw["timeout"]), ("/", {}, True, 3))
            self.assertEqual(kw["input"], source.encode())

    def test_worker_applies_filter_before_solving(self):
        worker = Path(smt_worker.__file__).resolve()
        code = """
import os, runpy, sys
sys.path.insert(0, sys.argv[2])
from cpe.generative import worker
isolate = worker.isolate
def checked():
    isolate()
    try:
        os.open('/', os.O_RDONLY)
    except PermissionError:
        os.write(1, b'denied\\n')
    else:
        raise SystemExit(2)
worker.isolate = checked
sys.argv = [sys.argv[1], "warm-simple"]
runpy.run_path(sys.argv[0], run_name="__main__")
"""
        p = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", code, worker,
                            worker.parents[2]], env={}, cwd="/", input=b"(assert true)",
                           capture_output=True, timeout=3, check=True)
        marker, observation = p.stdout.split(b"\n", 1)
        self.assertEqual(marker, b"denied")
        self.assertEqual(decode(observation)["status"], "sat")
