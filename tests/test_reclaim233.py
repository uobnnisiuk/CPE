"""A screened side proposal must earn its own place in the working product."""
import unittest
from unittest.mock import patch

import test_e107 as lab
from cpe.studio import runtime, salvage

SIDE = """def size(xs):
    twice = [i for i in xs]
    return len(twice)
def twice(xs): return 0"""
OTHER = "def size(xs): return 0\ndef twice(xs): return 4"


class Revisit(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_no_intervention_on_pass(self):
        for mode in ("baselegacya","basereclaima"):
            with patch.object(salvage,"revisit",side_effect=AssertionError):
                data,s = self.produce(mode,[lab.GOOD])
                self.assertEqual((len(data["attempts"]),s["calls"]),(1,1))
                self.assertEqual(runtime.allocation(mode),runtime.allocation("baseunita"))

    def test_early_completion(self):
        body = SIDE.replace("return 0","return 4")
        data,s = self.produce("basereclaimb",[body])
        a,b = data["attempts"]
        self.assertEqual(a["screen"]["checked"],0)
        self.assertEqual(a["text"].strip(),body)
        self.assertEqual((s["status"],s["calls"],b["selected"]),("Review",1,2))
        self.assertEqual(b["plan"]["route"],"reclaim")
        for mode in ("baseunitb","baselegacyb"):
            data,s = self.produce(mode,[body,lab.GOOD])
            self.assertEqual(s["calls"],2)
            self.assertNotIn("reclaim",[d["plan"]["route"] for d in data["attempts"]])

    def test_rejected_branch_supplies_later_component(self):
        data,s = self.produce("basereclaima",[SIDE,OTHER])
        sent = self.messages.copy()
        a,b,c,d = data["attempts"]
        self.assertEqual((b["selected"],c["base"],d["selected"]),(1,1,4))
        self.assertEqual(d["plan"]["route"],"reuse")
        self.assertEqual((s["status"],s["calls"]),("Review",2))
        self.assertEqual(d["units"]["size"],b["units"]["size"])
        self.assertEqual(d["units"]["twice"],c["units"]["twice"])
        self.produce("baseunita",[SIDE,OTHER]+[lab.GOOD]*4)
        self.assertEqual(sent,self.messages[:2])

    def test_preserve_reserve_and_bound_probes(self):
        with patch.object(salvage.reinvest,"fits",side_effect=lambda c,o,n:n==1):
            data,_ = self.produce("basereclaima",[SIDE,lab.GOOD])
            self.assertEqual(len(data["attempts"]),2)
        data,s = self.produce("basereclaima",[SIDE]*5)
        self.assertEqual(s["calls"],5)
        self.assertEqual([d["plan"]["route"] for d in data["attempts"]].count("reclaim"),1)
        self.assertEqual(data["attempts"][-1]["screen"]["checked"],0)
