import unittest
from unittest.mock import patch

import test_e107 as lab
from test_construct import events
from test_duties250 import SIZE,TWICE,WRONG
from test_regroup252 import contract
from cpe.studio import components,runtime


def order():
    o = contract()
    for a in o["api"]:
        a["tests"].append(dict(args=[[3,4]],expected=a["tests"][0]["expected"]))
    return o


class Revisit(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_first_independent_then_reconsider(self):
        for mode,start in [("baselinkworka",[]),("baseadaptworkb",["not python"])]:
            self.assertEqual(runtime.allocation(mode),runtime.allocation("basepairworka"))
            data,r = self.produce(mode,start+[SIZE,WRONG,"    return 2*shared_value"],order())
            self.assertEqual((r["status"],r["calls"]),("Review",len(start)+3))
            self.assertEqual(len(events(data,"duty-spec")),2)
            p, = events(data,"duty-review")
            self.assertEqual(p["prior"],[2])
            self.assertEqual(p["action"],"link")
            self.assertIn("shared_value",self.messages[-1])
            self.assertIn(SIZE,data["current"])
            self.assertTrue(events(data,"duty-link")[0]["install"])
            self.assertEqual(data["attempts"][-1]["plan"]["route"],"dependent")

    def test_earlier_contract_refusal_not_a_contradiction(self):
        d,r = self.produce("baselinkworka",[SIZE,"    return unknown(xs)","    return 2*shared_value"],order())
        self.assertEqual(r["status"],"Review")
        self.assertIsNone(events(d,"duty-review")[0]["prior"])

    def test_preserve_original_if_regression_and_repair_normally(self):
        d,r = self.produce("baselinkworkb",[SIZE,WRONG,"    return 4",TWICE],order())
        self.assertFalse(events(d,"duty-link")[0]["install"])
        self.assertEqual(d["attempts"][0]["plan"]["route"],"assemble")
        self.assertIn(WRONG,d["attempts"][0]["text"])
        self.assertEqual(r["status"],"Review")

    def test_no_evidence_no_switch(self):
        d,r = self.produce("baselinkworkb",[SIZE,WRONG,TWICE],contract())
        self.assertEqual(events(d,"duty-review")[0]["relation"]["reason"],"uncertain")
        self.assertFalse(events(d,"duty-link"))
        d,r = self.produce("baselinkworka",[SIZE,TWICE],order())
        self.assertFalse(events(d,"duty-review"))
        self.assertEqual(r["calls"],2)

    def test_deterministic_opportunity_and_fallback(self):
        for body in [TWICE,WRONG]:
            with patch.object(components,"consumer",return_value=([{}],"def twice(xs):\n"+body)):
                d,r = self.produce("baselinkworka",[SIZE,WRONG,"    return 2*shared_value"],order())
            self.assertEqual(r["calls"],2 if body==TWICE else 3)
            self.assertEqual(r["status"],"Review")

    def test_public_refutations_and_name_safety(self):
        o = order()
        def reason():
            return components.scope(o,"size","twice")["reason"]
        self.assertEqual(reason(),"possible")
        o["api"][1]["tests"][-1]["expected"] = 3
        self.assertEqual(reason(),"insufficient")
        o["api"][1]["tests"].pop()
        self.assertEqual(reason(),"unaligned")
        self.assertIsNone(components.use_result(o,"shared_value","twice"))

    def test_whole_opportunity_unchanged(self):
        d,r = self.produce("baseadaptworka",[lab.GOOD],order())
        self.assertEqual((r["calls"],r["status"]),(1,"Review"))
        self.assertFalse(events(d,"duty-spec"))
