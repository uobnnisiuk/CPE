import json
import unittest

import test_e107 as lab
from cpe.studio import emission, instruments
from test_construct import events


ORDER = dict(kind="library",linkage="dag/1",request="Emit running sums and indices of negatives.",
             files={"spec.md":"Zero based indices."},
             api=[dict(name=name,purpose=name,tests=[dict(args=[[2,-2,3]],expected=expect),
                                                      dict(args=[[]],expected=[])])
                  for name,expect in (("sums",[2,0,3]),("indices",[1]))])
MODEL = dict(init="total = 0",event="total += x\nsend_1 = total\nif x < 0:\n    send_2 = i")
BAD = "def sums(xs): return []\ndef indices(xs): return []"


class Emission(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_empty_reset_zero_and_order(self):
        product = emission.render(ORDER,MODEL)
        self.assertEqual(instruments.incident(ORDER,product)["verdict"],"Pass")
        self.assertEqual(instruments.incident(dict(ORDER,api=ORDER["api"][::-1]),product)["verdict"],"Pass")
        self.assertEqual(instruments.incident(ORDER,emission.render(
            ORDER,dict(MODEL,event=MODEL["event"].replace("x < 0","x > 0"))))["verdict"],"Fail")

    def test_blocks_cannot_reach_buffers_or_exit(self):
        for text in ("stream_1.clear()", "continue", "return 0", "break", "xs.clear()", "# only", "send_1 = 2)"):
            self.assertIsNone(emission.render(ORDER,dict(MODEL,event=text)))

    def test_keep_direct(self):
        data,r = self.produce("baseemita",[emission.render(ORDER,MODEL)],ORDER)
        self.assertEqual((r["status"],r["calls"]),("Review",1))
        self.assertFalse(events(data,"scan"))

    def test_edit(self):
        data,r = self.produce("baseemitb",[BAD,json.dumps(dict(MODEL,init="total = 1")),
                               json.dumps(dict(slot="init",replacement="total = 0"))],ORDER)
        self.assertEqual((r["status"],r["calls"]),("Review",3))
        self.assertEqual(data["current"],emission.render(ORDER,MODEL))
