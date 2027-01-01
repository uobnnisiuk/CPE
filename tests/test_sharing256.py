import unittest
from unittest.mock import patch

import test_e107 as lab
from test_construct import events
from test_regroup252 import contract, EMPTY, PART
from cpe.studio import reinvest, runtime

FILTER = "def size(xs): return [v for v in xs if v > 0]"
COUNT = "def twice(xs): return len(xs)"
USE = "    return len(size(xs))"


def order():
    o = contract()
    o["request"] = "List positive readings and give their count."
    tests = [[2,3],[-2,1],[-3,3,4],[1,1]]
    for i,a in enumerate(o["api"]):
        a["purpose"] = ("Positive readings","Number of positive readings")[i]
        a["tests"] = []
        for xs in tests:
            keep = [x for x in xs if x>0]
            a["tests"].append(dict(args=[xs],expected=len(keep) if i else keep))
    return o


class Sharing(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_projection_preserves_both_bodies_and_slot(self):
        for mode in ("basecoherea","baseconciseb"):
            self.assertEqual(runtime.allocation(mode),runtime.allocation("basepairworka"))
            data,r = self.produce(mode,[FILTER+"\n"+COUNT],order())
            a,b = data["attempts"]
            p, = events(data,"synthesis")
            self.assertEqual(p["edit"]["changed_failures"],[2,3])
            self.assertEqual(p["edit"]["fixed"],[1,4])
            self.assertEqual(a["sources"]["size"],b["sources"]["size"])
            self.assertEqual(b["units"]["part_1"],COUNT.replace("twice","part_1")+"\n")
            self.assertEqual((r["calls"],r["status"],b["selected"]),(1,"Review",2))

    def test_identical_trigger_different_supply(self):
        texts = []
        for style in ("pairwork","cohere","concise"):
            data,r = self.produce("base"+style+"a",[EMPTY,PART],contract())
            evidence, = events(data,"regroup")
            self.assertEqual(evidence["evidence"]["failures"],[1,3])
            self.assertEqual(r["status"],"Review")
            texts.append(self.messages)
        self.assertEqual(texts[0],texts[1])
        self.assertEqual(texts[1][1].split("\nTwo public observations")[0],texts[2][1])
        self.assertEqual(texts[1][0],texts[2][0])

    def test_fixed_point_failure_and_incompatible_inputs(self):
        for change in ("fixed","mismatch","conflict","multiplicity"):
            spec = order()
            test = spec["api"][1]["tests"]
            if change=="fixed":
                test[0]["expected"] = 9
            if change=="mismatch":
                test[2]["args"] = [[4,2]]
            if change=="conflict":
                test[2]["args"] = [[-3,1]]
                spec["api"][0]["tests"][2].update(args=[[-3,1]],expected=[1])
                test[2]["expected"] = 3
            base = FILTER
            if change=="multiplicity":
                base = "def size(xs): return [xs[-1], xs[-1]]"
                for t in spec["api"][0]["tests"]:
                    t["expected"] = [t["args"][0][-1]]*2
            data,r = self.produce("basecoherea",[base+"\n"+COUNT,"    return 0",USE,
                                                  USE,lab.GOOD],spec)
            self.assertFalse(events(data,"synthesis"))

    def test_no_extra_check_without_reserve(self):
        real = reinvest.fits
        with patch.object(reinvest,"fits",lambda c,amount,n: False
                          if len(amount)==4 and n==5 else real(c,amount,n)):
            data,r = self.produce("basecoherea",[FILTER+"\n"+COUNT,USE],order())
        self.assertFalse(events(data,"synthesis"))
        self.assertEqual(r["calls"],2)

    def test_partial_composition_does_not_replace_work(self):
        spec = order()
        body = "def twice(xs): return 0 if xs==[1] else len(xs)"
        data,r = self.produce("basecoherea",[FILTER+"\n"+body,USE],spec)
        a,b,c = data["attempts"]
        self.assertTrue(b["added"])
        self.assertEqual((b["selected"],c["base"],r["status"]),(1,1,"Review"))

    def test_lost_direct_call_rebinds_only_the_consumer(self):
        spec = order()
        bad = FILTER+"\ndef twice(xs): return len(size(xs))+1"
        data,r = self.produce("basecohereb",[bad,"    return 2","    return len(shared_value)"],spec)
        a,b,hypothesis,c = data["attempts"]
        self.assertEqual(a["sources"]["size"],c["sources"]["size"])
        self.assertEqual(hypothesis["plan"]["route"],"synthesis")
        self.assertEqual(hypothesis["selected"],b["number"])
        used, = [p for p in events(data,"example") if p["condition"]=="result"]
        self.assertEqual((used["reason"],used["prior"],used["slot"]),("lost dependency",1,3))
        self.assertIn("shared_value = size(xs)",c["text"])
        self.assertEqual(r["status"],"Review")
