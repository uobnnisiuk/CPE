import json
import unittest
import test_e107 as lab
from test_construct import events
from cpe.studio import contrast, runtime

BASE = """def size(xs):
    n = len(xs)
    n = 0
    return n*0
def twice(xs): return 2*size(xs)
"""
ASK = json.dumps(dict(xs=[3,4,5],watch="n at return",expected="three"))


def edit(one="pass",two="return n"):
    return json.dumps(dict(reason="ablation",lineA="3",codeA=one,lineB="4",codeB=two))


class Contrast(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_direct(self):
        self.assertEqual(runtime.allocation("isolateunit"),runtime.allocation("tracepair"))
        data,r = self.produce("tracepair",[lab.GOOD])
        self.assertEqual(r["calls"],1)
        self.assertFalse(events(data,"measurement"))

    def test_hidden_change(self):
        data,r = self.produce("tracepair",[BASE,ASK,edit()])
        self.assertEqual((r["calls"],r["status"]),(3,"Review"))
        self.assertEqual([d["selected"] for d in data["attempts"]],[1,1,1,4])
        x, = events(data,"interventions")
        a,b,both = [x["arms"][i] for i in ("A","B","AB")]
        self.assertTrue(a["sampleChanged"])
        self.assertFalse(a["outputChanged"] or b["outputChanged"])
        self.assertEqual(both["gained"],[1,2])
        self.assertEqual(len(events(data,"measurement")),4)

    def test_fallback_and_reconstruction(self):
        data,r = self.produce("tracepair",[BASE,"invalid",edit(two="x = 4"),"    return len(xs)"])
        self.assertTrue(events(data,"hypothesis")[0]["plan"]["fallback"])
        self.assertIn("Measured on earlier size",self.messages[-1])
        self.assertEqual(r["status"],"Review")
        self.assertEqual(data["attempts"][-1]["plan"]["target"],"size")

    def test_no_cross_line_edit(self):
        draft = dict(text=BASE)
        self.assertFalse(list(contrast.variants(lab.ORDER,draft,edit("x = 1\n    y = 0",""))))

    def test_refusal_is_unknown(self):
        data,r = self.produce("tracepair",[BASE,ASK,edit("import os","return n*2"),"    return len(xs)"])
        x, = events(data,"interventions")
        self.assertIsNone(x["arms"]["A"]["sampleChanged"])
        self.assertEqual(r["status"],"Review")
