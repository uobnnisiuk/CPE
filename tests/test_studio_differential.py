"""Synthetic controls for the maintenance observation device."""
import json
import unittest
from unittest.mock import patch

from cpe.generative import equipment
from cpe.plant import version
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
        self.assertEqual(len(row["errors"]), 2)
        self.assertEqual(row["trials"], 0)
        self.assertNotIn("__class__", repr(row))

    def test_probe_contract_is_opt_in_and_bounded_in_worker(self):
        spec = dict(name="f", args=["xs"], uses=[], probes=[[]])
        for kwargs in ({}, dict(observe=True, external=True)):
            result = equipment.inspect(self.source, [spec], **kwargs)
            self.assertEqual(result["verdict"], "Inconclusive")
        for probes in ([], [[]] * 17, [[False]], [[0] * 31], [["<|"]]):
            reply = equipment.inspect(self.source, [dict(spec, probes=probes)], observe=True)
            self.assertNotIn("observations", reply)
            self.assertNotIn("verdict", reply)

    @patch("cpe.studio.differential.equipment.inspect")
    def test_invalid_samples_and_worker_faults(self, inspect):
        for bad in ([[True]], [[1000001]], [["x" * 81]], [[0] * 31], [[]] * 17, "bad"):
            row = contrast(self.order, self.source, self.source, bad)
            self.assertEqual(row["status"], "unavailable")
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
        self.assertNotIn("diagnostic", repr(row))
