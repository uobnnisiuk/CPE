"""Synthetic controls for the maintenance observation device."""
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from cpe.generative import equipment
from cpe.plant import version
from cpe.studio import differential, probe_worker
from cpe.studio.differential import DEVICE, contrast


class DifferentialTests(unittest.TestCase):
    def setUp(self):
        self.source = "def f(xs): return xs"
        self.order = dict(kind="maintenance", files={"module.py": self.source},
                          examples=[dict(args=[[7, 8]], expected=["unused"])])

    def test_fresh_same_inputs_only_and_no_judgement(self):
        other = "def f(xs): return list(xs)"
        self.assertEqual(DEVICE.roles, {"L1"})
        row = DEVICE.run(self.order, self.source, other, [[99], [99], [7, 8]])
        self.assertEqual(row["status"], "agreement")
        self.assertEqual(row["executions"], 4)
        self.assertNotIn("verdict", row)
        self.assertIsNone(row["witness"])
        self.assertEqual((row["original"], row["alternative"]), (version(self.source), version(other)))
        inputs = [r["input"] for r in row["comparisons"]]
        self.assertEqual(len(inputs), len(set(map(tuple, inputs))))
        self.assertLessEqual(len(inputs), 16)
        self.assertEqual(row["compared"], row["trials"])
        self.assertEqual(row["trials"], row["probes"])
        self.assertEqual(row["probes"], len(inputs))
        self.assertNotIn([7, 8], inputs)
        for seq in ([], [7], [7, 7], [7] * 30, [8, 7], [99], [-1], [0]):
            self.assertIn(seq, inputs)
        for item in row["comparisons"]:
            self.assertEqual(item["original"], {"value": item["input"]})
            self.assertEqual(item["original"], item["alternative"])
        self.order["examples"][0]["expected"] = None
        self.assertEqual(row, contrast(self.order, self.source, other, [[99]]))

    def test_type_and_suffix_are_compared_without_truncation(self):
        for x, y in (("None", "False"), ("[{'key': 1}]", "[{'key': True}]"),
                     ("'a' * 300 + 'X'", "'a' * 300 + 'Y'")):
            row = contrast(self.order, "def f(xs): return " + x, "def f(xs): return " + y)
            self.assertEqual(row["status"], "disagreement")
            self.assertEqual(row["witness"]["input"], [])
            self.assertIs(row["witness"]["equal"], False)
            self.assertEqual(row["witness"], row["comparisons"][0])
        self.assertEqual(row["witness"]["alternative"]["value"], "a" * 300 + "Y")

    def test_string_inputs_and_runtime_exception(self):
        self.order["examples"][0]["args"] = [["Ab", "cd"]]
        row = contrast(self.order, "def f(xs): return xs[0]",
                       "def f(xs): return xs[0] if xs else None", [])
        self.assertEqual(row["witness"], dict(input=[], original=dict(error="raised IndexError"),
                                              alternative=dict(value=None), equal=False))
        self.assertIn([""], [r["input"] for r in row["comparisons"]])
        self.assertTrue(all(type(x) is str for r in row["comparisons"] for x in r["input"]))

    def test_unusable_results_never_establish_agreement_or_disagreement(self):
        for body in ("xs.append(42); return xs", "return ('a',)", "return {1: 'a'}",
                     "return float('nan')", "return 'x' * 4097", "xs = []; xs.append(xs); return xs"):
            with self.subTest(body=body):
                row = contrast(self.order, "def f(xs): " + body, self.source)
                self.assertEqual(row["status"], "unavailable")
                self.assertIsNone(row["witness"])
                self.assertEqual(row["compared"], 0)
                self.assertIn("error", row["comparisons"][0]["original"])
                self.assertEqual(row["comparisons"][0]["alternative"], dict(value=[]))
                json.dumps(row, allow_nan=False)

    def test_both_sources_strictly_checked(self):
        row = contrast(self.order, "def f(xs): return xs.__class__", "def f(z): return z")
        self.assertEqual(row["status"], "unavailable")
        self.assertEqual(row["executions"], 4)
        self.assertEqual(len(row["errors"]), 2)
        self.assertEqual(row["trials"], 0)
        self.assertNotIn("__class__", repr(row))

    @patch("cpe.studio.differential._run")
    def test_unstable_repeat_suppresses_entire_ledger(self, inspect):
        other = "def f(xs): return list(xs)"
        for side, first, second in (
                ("original", dict(value="{'a', 'b'}"), dict(value="{'b', 'a'}")),
                ("alternative", dict(value=[True]), dict(value=[1])),
                ("original", dict(value=-0.0), dict(value=0.0)),
                ("alternative", dict(error="raised IndexError"), dict(value=None))):
            counts = {"original": 0, "alternative": 0}

            def observe(source, spec):
                name = "original" if source == self.source else "alternative"
                counts[name] += 1
                rows = [dict(value="withhold " + name) for _ in spec["probes"]]
                if name == side:
                    rows[-1] = first if counts[name] == 1 else second
                return dict(observations=rows)

            with self.subTest(side=side, first=first):
                inspect.side_effect = observe
                row = contrast(self.order, self.source, other)
                self.assertEqual(counts, {"original": 2, "alternative": 2})
                self.assertEqual(row["executions"], 4)
                self.assertEqual(row["status"], "unavailable")
                self.assertEqual(row["errors"], [side + " unstable observations"])
                self.assertEqual((row["trials"], row["compared"]), (0, 0))
                self.assertIsNone(row["witness"])
                self.assertEqual(row["comparisons"], [])
                self.assertNotIn("withhold", json.dumps(row))

    @patch("cpe.studio.differential._run")
    def test_identical_program_cannot_disagree_with_itself(self, inspect):
        def alternate(source, spec):
            value = inspect.call_count % 2
            return dict(observations=[dict(value=value) for _ in spec["probes"]])

        inspect.side_effect = alternate
        row = contrast(self.order, self.source, self.source)
        self.assertEqual(row["status"], "unavailable")
        self.assertEqual(row["errors"], ["identical source unstable observations"])
        self.assertEqual(row["comparisons"], [])
        self.assertIsNone(row["witness"])

    def test_probe_contract_is_opt_in_and_bounded_in_worker(self):
        spec = dict(name="f", args=["xs"], uses=[], probes=[[]])
        for kwargs in ({}, dict(observe=True), dict(observe=True, external=True)):
            result = equipment.inspect(self.source, [spec], **kwargs)
            self.assertEqual(result["verdict"], "Inconclusive")
        for probes in ([], [[]] * 17, [[False]], [[0] * 31], [["<|"]]):
            reply = differential._run(self.source, dict(spec, probes=probes))
            self.assertEqual(reply, {"error": "invalid candidate or probe contract"})
        self.assertNotIn("observations", differential._run(self.source, dict(spec, tests=[])))

    def test_execution_is_child_only_and_requires_isolated_startup(self):
        self.assertFalse(hasattr(probe_worker, "observe_probes"))
        spec = dict(name="f", args=["xs"], uses=[], probes=[[3]])
        payload = json.dumps(dict(source=self.source, spec=spec)).encode()
        for flags in (["-S", "-B"], ["-I", "-B"], ["-I", "-S"]):
            with self.subTest(flags=flags):
                run = subprocess.run([sys.executable, *flags, probe_worker.__file__],
                                     input=payload, env={}, cwd="/", capture_output=True, timeout=3)
                self.assertNotEqual(run.returncode, 0)
                self.assertEqual(run.stdout, b"")
        self.assertEqual(differential._run(self.source, spec), {"observations": [{"value": [3]}]})

    @patch("cpe.studio.differential._run")
    def test_invalid_samples_and_worker_faults(self, inspect):
        for bad in ([[True]], [[1000001]], [["x" * 81]], [[0] * 31], [[]] * 17, "bad"):
            row = contrast(self.order, self.source, self.source, bad)
            self.assertEqual(row["status"], "unavailable")
            self.assertEqual(row["executions"], 0)
        inspect.assert_not_called()
        for answer in (dict(verdict="Pass"), dict(observations=[]), None):
            inspect.return_value = answer
            row = contrast(self.order, self.source, self.source)
            self.assertEqual(row["status"], "unavailable")
            self.assertEqual(row["trials"], 0)
        for invalid in (dict(value=float("nan")), dict(error="bogus"), dict(value=(1,))):
            inspect.return_value = dict(observations=[invalid] * row["probes"])
            row = contrast(self.order, self.source, self.source)
            self.assertEqual(row["status"], "unavailable")
            self.assertEqual(row["trials"], 0)
        inspect.side_effect = OSError("private diagnostic")
        row = contrast(self.order, self.source, self.source)
        self.assertEqual(row["status"], "unavailable")
        self.assertEqual(row["executions"], 4)
        self.assertNotIn("diagnostic", repr(row))
