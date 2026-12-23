"""Commissioning checks use synthetic inputs, never independent acceptance fixtures."""
from copy import deepcopy
import subprocess
import unittest
from unittest.mock import patch

from cpe.generative import clarify, dataflow, equipment
from cpe.plant import Halt, version
from cpe.qualification import inspect_term


def case(values):
    return dict(args=[values], expected=dict(amount=sum(values), size=len(values),
                                             loss=-sum(v for v in values if v < 0)))


class Qualification(unittest.TestCase):
    def setUp(self):
        self.api = dict(name="reconcile", args=["deltas"], spec="Signed adjustments.",
                        fields=dict(amount="Net", size="Count", loss="Magnitude of losses"),
                        tests=[case(v) for v in ([], [0], [7, -2], [-5], [3, 3, 3])])
        self.checks = [case([n, -4, 0]) for n in range(10)] + [case([1000, -1000]), case([-9]*32)]
        self.term = "sum(abs(lt(series,0)))"

    def inspect(self):
        return inspect_term(self.term, self.api, self.checks, "loss")

    def test_real_isolated_projection_and_replay(self):
        before = deepcopy((self.api, self.checks))
        with patch.object(equipment, "inspect", wraps=equipment.inspect) as probe:
            evidence = self.inspect()
        source, functions = probe.call_args.args
        self.assertIn("def inspect_projection(series):", source)
        self.assertNotIn("deltas", source)
        self.assertEqual([*functions[0]["tests"][-1]["expected"]], ["projection"])
        self.assertEqual(evidence["signature"], version([
            t["expected"]["loss"] for t in self.api["tests"] + self.checks]))
        self.assertEqual(evidence["source"], version(source))
        self.assertEqual((evidence["public"], evidence["supplementary"], evidence["checked"]),
                         (5, 12, 17))
        self.assertEqual(evidence, self.inspect())
        self.assertEqual(before, (self.api, self.checks))
        self.assertNotIn("expected", str(evidence))

    def test_sandbox_and_interpreter_veto_independently(self):
        with patch.object(dataflow, "lower", return_value="0"), self.assertRaises(Halt):
            self.inspect()
        with patch.object(clarify, "vector", return_value=0), self.assertRaises(Halt):
            self.inspect()
        with patch.object(equipment, "inspect", side_effect=subprocess.TimeoutExpired("qa", 5)), \
                self.assertRaises(Halt):
            self.inspect()
        for verdict, checked in (("Pass", 16), ("Inconclusive", 17), ("Fail", 17)):
            with patch.object(equipment, "inspect", return_value=dict(
                    verdict=verdict, checked=checked, errors=[])), self.assertRaises(Halt):
                self.inspect()

    def test_wrong_contract(self):
        for term in ("sum(deltas)", "sum(series)", "sum(series);pass", "abs(sum(series))",
                     "count(gt(series,1))", "series", "1"):
            with self.subTest(term=term), self.assertRaises(Halt):
                inspect_term(term, self.api, self.checks, "loss")
        with self.assertRaises(Halt):
            inspect_term(self.term, self.api, self.checks, "other")
        for api in (dict(self.api, args=["x", "y"]), dict(self.api, tests=self.api["tests"][:-1])):
            with self.assertRaises(Halt):
                inspect_term(self.term, api, self.checks, "loss")

    def test_supplementary_coverage_and_no_disclosure(self):
        for invalid in (self.checks[0], self.api["tests"][0], case([True]), case([1001]),
                        case([0]*33), dict(args=[[]], expected={"loss": 0}),
                        dict(args=[[1]], expected=dict(amount=True, size=1, loss=0))):
            with self.subTest(invalid=invalid), self.assertRaises(Halt):
                inspect_term(self.term, self.api, self.checks[:-1]+[invalid], "loss")
        with self.assertRaises(Halt):
            inspect_term(self.term, self.api, self.checks[:-1], "loss")
        self.checks[-1]["expected"]["loss"] = 123456789
        with self.assertRaises(Halt) as error:
            self.inspect()
        self.assertNotIn("123456789", str(error.exception))
