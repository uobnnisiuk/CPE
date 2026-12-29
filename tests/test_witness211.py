import unittest
from unittest.mock import patch

from cpe.studio import projection
from study_witness211 import compare


class Witness(unittest.TestCase):
    def test_opt_in_exposes_only_complete_short_lists(self):
        def fit(xs, needed):
            job = dict(provider="signal",target="report",
                       examples=[dict(xs=xs,history=xs,needed=needed)]*2)
            original = projection.match(job)
            actual = projection.match(job,alternatives=True)
            choices = actual.pop("alternatives",None)
            self.assertEqual(actual,original)
            return original,choices
        ordinary,choices = fit([4,1,5,2],[2,3])
        self.assertEqual(len(choices),ordinary["ties"])
        self.assertEqual(len(set(choices)),2)
        self.assertEqual(choices[0],ordinary["emit"])
        ambiguous,choices = fit([1,2,3],[2,3])
        self.assertGreater(ambiguous["ties"],8)
        self.assertIsNone(choices)

    def test_distinguish_silence_and_incomplete_runs(self):
        job = dict(provider="s",target="t",examples=[dict(xs=[2,4,5])])
        two = "def s(xs): return xs\ndef t(xs): return [len(xs)]\n"
        with patch("study_witness211.linked_worker.sample",return_value=None):
            self.assertEqual(compare(job,[two,two],[2,4])["status"],"incomplete")
        self.assertEqual(compare(job,[two,two],[2,4],budget=3)["status"],"hold")
        other = two.replace("[len(xs)]","[len(xs)+1]")
        row = compare(job,[two,other],[2,4],budget=1)
        self.assertEqual(row["completed"],1)
        self.assertEqual(row["witness"],dict(xs=[2],s=[2],t=dict(A=[1],B=[2])))
        drift = other.replace("return xs","return []")
        result = compare(job,[two,drift],[2,4],budget=1)
        self.assertEqual(result["status"],"different supplies")
        self.assertIsNone(result["witness"])
