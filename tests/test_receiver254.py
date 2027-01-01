import unittest
from unittest.mock import patch

import test_e107 as lab
from test_construct import events
from test_regroup252 import contract
from cpe.studio import folding, reinvest

INITIAL = "def size(xs): return []\ndef twice(xs): return []"
PAIR = "    return tuple(xs), tuple(xs + xs)"


def order():
    o = contract()
    o["request"] = "Make single and doubled copies. Both functions return lists of integers."
    for multiplier,api in enumerate(o["api"],1):
        for test in api["tests"]:
            test["expected"] = test["args"][0]*multiplier
    return o


class Receiver(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_no_new_model_call_and_same_producer(self):
        from cpe.studio import runtime
        self.assertEqual(runtime.allocation("basereceivera"),runtime.allocation("basepairworka"))
        data,r = self.produce("basereceivera",[INITIAL,PAIR],order())
        a,b,c = data["attempts"]
        self.assertEqual((r["status"],r["calls"]),("Review",2))
        self.assertEqual([a["selected"],b["selected"],c["selected"]],[1,1,3])
        self.assertEqual(b["trace"]["passed"],[])
        self.assertEqual(c["added"],[1,3])
        self.assertEqual(b["units"]["part_1"],c["units"]["part_1"])
        self.assertEqual(events(data,"handover")[0]["edit"]["fields"],[0,1])
        original = self.messages[:]
        other,_ = self.produce("basepairworka",[INITIAL,PAIR,"    return xs","    return xs+xs"],order())
        self.assertEqual(original,self.messages[:2])
        self.assertEqual(other["attempts"][1]["text"],b["text"])
        self.assertFalse(events(other,"handover"))

    def test_do_not_rewrite_the_passing_receiver(self):
        data,r = self.produce("basereceiverb",[INITIAL,"    return xs[:], tuple(xs+xs)"],order())
        self.assertEqual(events(data,"handover")[0]["edit"]["fields"],[1])
        self.assertEqual(r["status"],"Review")
        _,b,c = data["attempts"]
        self.assertEqual(b["units"]["size"],c["units"]["size"])

    def test_no_promotion_on_partial_or_wrong_values(self):
        data,r = self.produce("basereceivera",[INITIAL,"    return tuple(xs), tuple(xs)",
                                                "    return xs","    return xs+xs"],order())
        repair = data["attempts"][2]
        self.assertEqual(repair["trace"]["passed"],[1,2,4])
        self.assertEqual(repair["selected"],1)
        self.assertEqual(r["calls"],4)
        self.assertEqual(r["status"],"Review")

    def test_reject_ambiguous_provenance_and_mixed_evidence(self):
        o = order()
        data,_ = self.produce("basereceivera",[INITIAL,PAIR],o)
        row = data["attempts"][1]
        body = "def part_1(xs):\n"+PAIR
        self.assertIsNone(folding.delivery(dict(o,request="Two outputs."),body,row))
        self.assertIsNone(folding.delivery(o,body+" ",row))
        self.assertIsNone(folding.delivery(o,body,data["attempts"][0]))
        altered = order()
        altered["api"][1]["tests"][0]["expected"] = 3
        self.assertIsNone(folding.delivery(altered,body,row))
        for reply in ("    if not xs: return [], []\n"+PAIR, "    return ([], []), ([], [])",
                      "    return sorted(xs), xs", "    return missing(xs), tuple(xs)"):
            trial,_ = self.produce("basereceivera",[INITIAL,reply,"    return xs","    return xs+xs"],o)
            self.assertFalse(events(trial,"handover"))

    def test_reserve_later_calls(self):
        fits = reinvest.fits
        with patch.object(reinvest,"fits",lambda c,out,n:False if out==[1600]*3 and n==4
                          else fits(c,out,n)):
            data,_ = self.produce("basereceivera",[INITIAL,PAIR,"    return xs","    return xs+xs"],order())
        self.assertFalse(events(data,"handover"))
