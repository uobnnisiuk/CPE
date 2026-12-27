import json
import unittest

import test_e107 as lab
from test_construct import events
from cpe.studio import runtime


class Sharing(unittest.TestCase):
    produce = lab.LabIntegration.produce
    rule = json.dumps(dict(provider="size",consumer="twice",rule="Twice the length",action="derive"))
    alone = "def size(xs): return len(xs)\ndef twice(xs): return 0"

    def test_direct(self):
        d,r = self.produce("sharedrule",[lab.GOOD])
        self.assertEqual(r["calls"],1)
        self.assertFalse(events(d,"dependency"))

    def test_infer_before_view(self):
        d,r = self.produce("sharedrule",[self.alone,self.rule,"    return shared_value * 2"])
        self.assertNotIn("return 0",self.messages[1])
        self.assertEqual(r["status"],"Review")
        self.assertEqual(len(events(d,"derive-use")),1)
        self.assertIn("shared_value = size(xs)",d["current"])
        self.assertEqual(d["attempts"][0]["sources"]["size"],d["attempts"][1]["sources"]["size"])

    def test_producer_first(self):
        d,r = self.produce("sharedrule",[self.alone.replace("len(xs)","0"),self.rule,
                                       "    return len(xs)","    return shared_value*2"])
        self.assertEqual([t["trace"]["passed"] for t in d["attempts"]],[[],[1],[1,2]])
        self.assertEqual(r["status"],"Review")

    def test_recover(self):
        d,r = self.produce("sharedrule",[self.alone,self.rule,"    return shared_value",
                                        "    return len(xs)*2"])
        self.assertEqual(r["status"],"Review")
        self.assertNotIn("shared_value",d["current"])

    def test_independent(self):
        d,r = self.produce("sharedrule",[lab.BAD,self.rule.replace("derive","independent"),
                                        "    return 2*size(xs)"])
        self.assertFalse(events(d,"derive-use"))
        self.assertEqual(r["status"],"Review")

    def test_no_cycle(self):
        old = "def size(xs): return twice(xs)//2\ndef twice(xs): return 2"
        d,r = self.produce("sharedrule",[old,self.rule,"    return 2*len(xs)"])
        self.assertFalse(events(d,"derive-use"))
        self.assertEqual(r["status"],"Review")
        self.assertEqual(runtime.allocation("sharedrule"),runtime.allocation("isolateunit"))
