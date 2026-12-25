from copy import deepcopy
from pathlib import Path
import unittest

from cpe.plant import Halt
from study_prefix import cases, changes, compare, load


class PublicTransitions(unittest.TestCase):
    def test_checked_prefix_only(self):
        passed,failed = cases(["a","b","c"],dict(verdict="Fail",checked=2,failures=[[2,"mutation"]]))
        self.assertEqual(changes({"a","b","c"},passed,failed),
                         dict(passed=["a"],retained=["a"],now_failed=["b"],now_unknown=["c"]))
        for verdict in ("Fail","Inconclusive"):
            self.assertEqual(cases(["a"],dict(verdict=verdict,checked=1)),(set(),set()))
        with self.assertRaises(Halt):
            cases(["a"],dict(verdict="Fail",checked=0,failures=[[1,"no test"]]))

    @classmethod
    def setUpClass(cls):
        cls.old = load(Path(__file__).resolve().parents[1]/"records/e96","relink")["replica"]

    def test_identical_except_time(self):
        new = deepcopy(self.old)
        for e in new["events"]:
            if "elapsed_ns" in e["details"]:
                e["details"]["elapsed_ns"] += 1
        result = compare(self.old,new)
        self.assertEqual({k:v["matched"] for k,v in result["prefix"].items()},
                         dict(calls=13,requests=13,components=9,integrations=3,products=3,versions=3))
        self.assertEqual(result["old_refusal"]["insufficient"],["tools"])
        self.assertEqual(result["old_refusal"]["available"]["tools"],3)
        self.assertEqual(result["old_refusal"]["required"]["tools"],4)
        self.assertIsNone(result["first_extra_round"])
        self.assertEqual(new["cases"][1]["units"]["retained"],["reading_copy.2","word_totals.2"])
        self.assertEqual(new["cases"][1]["integrated"]["passed"],[])

    def test_divergence_before_extended_round(self):
        new = deepcopy(self.old)
        new["limits"]["tools"] += 1
        new["rows"].append(deepcopy(new["rows"][-1]))  # stand-in for a fourth integration
        new["stop"] = None
        extra = compare(self.old,new)["first_extra_round"]
        self.assertTrue(extra["identical_through_prior_round"])
        self.assertEqual(extra["new"]["round"],4)
        first = next(e["details"] for e in new["events"] if e["event"]=="Inference")
        first["response"]["text"] += " changed"
        result = compare(self.old,new)
        self.assertFalse(result["first_extra_round"]["identical_through_prior_round"])
        self.assertEqual(result["prefix"]["calls"]["first_difference"],["response"])
        self.assertEqual(result["prefix"]["requests"]["matched"],13)
