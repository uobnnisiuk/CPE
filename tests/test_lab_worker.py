"""Observation contracts use synthetic programs only, always through the isolated worker."""
import json
import subprocess
import unittest
from unittest.mock import patch

from cpe.studio.lab_worker import run


class LabTests(unittest.TestCase):
    def test_virtual_files_support_independent_tests_and_partial_traces(self):
        files = {"test.py": "def probe(xs): return [[n, scale(n)] for n in xs]",
                 "parts.py": "def scale(n): return 2*plus(n)\ndef plus(z): return z+1",
                 "scratch.py": "def unused(xs): return 1"}
        self.assertEqual(run(files, "probe", [1, 3], trace=False),
                         dict(ok=True, value=[[1, 4], [3, 8]], executions=2))
        self.assertEqual(run({"a.py": "def a(xs): return {'item': xs, 'flag': True}"},
                             "a", ["s", 3]), dict(ok=True, value={"item": ["s", 3], "flag": True},
                                                  executions=2))

    def test_trace_snapshots_only_entry_locals_including_before_error(self):
        src = {"entry.py": "def go(xs):\n    rows = []\n    for n in xs:\n"
                           "        rows.append(step(n))\n    return rows",
               "lib.py": "def step(n):\n    other = 6\n    return other // n"}
        observed = run(src, "go", [1, 3, 0])
        self.assertEqual(observed["error"], "lib.py:3 ZeroDivisionError")
        trace = observed["trace"]
        self.assertEqual([row["locals"]["rows"] for row in trace if "rows" in row["locals"]],
                         [[], [6], [6, 2]])
        self.assertTrue(all(row["after"] in (2, 3, 4) and "other" not in row["locals"]
                            for row in trace))
        self.assertNotIn("trace", run(src, "go", [1, 3, 0], trace=False))

    def test_trace_is_bounded_and_skips_unsupported_values(self):
        src = {"trial.py": "def trial(xs):\n    t = set()\n    big = [1]*300\n"
                           "    for n in range(1000):\n        t.add(n)\n    return len(t)"}
        observed = run(src, "trial", [])
        self.assertEqual(observed["value"], 1000)
        trace = observed["trace"]
        self.assertLessEqual(len(trace), 12)
        self.assertLessEqual(len(json.dumps(trace)), 1536)
        self.assertTrue(all(row["locals"].keys() == {"n"} for row in trace))

    def test_virtual_location_only_on_failure(self):
        observed = run({"main.py": "def main(xs): return leaf(xs)",
                        "leaf.py": "def leaf(values):\n    return values[4]"}, "main", [])
        self.assertEqual(observed, dict(ok=False, error="leaf.py:2 IndexError", executions=2))
        report = run({"draft.py": "def go(xs): return ["}, "go", [])
        self.assertEqual(report, dict(ok=False, error="draft.py:1 SyntaxError", executions=2))

    def test_validation_applies_to_every_function_before_execution(self):
        main = "def trial(xs): return xs"
        for invalid in ("print(1)", "def a(x): import os",
                        "def a(x): return open('x') if False else []",
                        "def a(x): return x.__class__", "def a(x): return a(x)",
                        "def a(x): return b(x)\ndef b(x): return a(x)",
                        "def a(x): return trial", "def a(x): return trial(x,x)",
                        "def a(x=1): return x", "def a(x): return b(x)",
                        "def trial(x): return x", "def abs(t): return t",
                        "def __x(t): return t", "@trial\ndef a(x): return x",
                        "\n".join(f"def f{i}(x): return x" for i in range(16))):
            with self.subTest(invalid=invalid):
                result = run({"main.py": main, "extra.py": invalid}, "trial", [])
                self.assertFalse(result["ok"])
                self.assertNotIn("value", result)
                self.assertNotIn("verdict", result)

    def test_malformed_request_never_launches(self):
        src = "def f(xs): return xs"
        file = {"f.py": src}
        with patch("cpe.studio.lab_worker.subprocess.run") as launch:
            for files, entry, xs in [(file, "bad()", []), (file, "f", [1] * 31),
                                     (file, "f", [1.5]), (file, "f", [["value"]]),
                                     (file, "f", ["<|"]), (file, "f", ["a"*81]),
                                     (file, "f", [-1000001]), ({"../f.py": src}, "f", []),
                                     ({"file": src}, "f", []), ({"f.py": "é"*17000}, "f", []),
                                     ({f"f{i}.py": src for i in range(9)}, "f", [])]:
                self.assertEqual(run(files, entry, xs),
                                 dict(ok=False, executions=0, error="invalid experiment request"))
            launch.assert_not_called()

    def test_mutation_unbounded_and_unsupported_results_are_refused(self):
        for body in ("xs.append(2)\n    return 1", "return [1]*257", "return 'Q'*4097",
                     "return (1,2)", "return float('nan')", "return '<'+chr(124)",
                     "return chr(55296)", "return {2: 4}", "return [[[[[[[[[0]]]]]]]]]"):
            with self.subTest(body=body):
                result = run({"test.py": "def trial(xs):\n    "+body}, "trial", [])
                self.assertFalse(result["ok"])
                self.assertNotIn("value", result)

    def test_contradictory_types_timeout_and_isolation_failure(self):
        def reply(value):
            return subprocess.CompletedProcess([], 0, stdout=b'{"ok":true,"value":'+value+b'}')

        for replies, reason in [([reply(b"1"), reply(b"true")], "inconsistent observations"),
                                ([reply(b"1"), OSError()], "inconsistent observations"),
                                ([subprocess.TimeoutExpired("worker", 3), OSError()],
                                 "resource or isolation failure")]:
            with patch("cpe.studio.lab_worker.subprocess.run", side_effect=replies) as launch:
                result = run({"trial.py": "def trial(xs): return 1"}, "trial", [])
                self.assertEqual(result, dict(ok=False, executions=2, error=reason))
                self.assertEqual(launch.call_count, 2)
                for args, opts in launch.call_args_list:
                    self.assertEqual(args[0][1:4], ["-I", "-S", "-B"])
                    self.assertEqual(opts["env"], {})
                    self.assertTrue(opts["close_fds"])
                    self.assertEqual(opts["cwd"], "/")
                    self.assertEqual(opts["timeout"], 3)
