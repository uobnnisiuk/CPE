import unittest

import test_e107 as lab
from test_construct import events
from cpe.studio import runtime


class Omission(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_no_intervention(self):
        self.assertEqual(runtime.allocation("retrywhole"),runtime.allocation("omittrial"))
        for sequence in ([lab.GOOD],[lab.BAD,lab.GOOD]):
            data,s = self.produce("omittrial",sequence)
            self.assertEqual(s["calls"],len(sequence))
            self.assertFalse(events(data,"omission"))

    def test_rejected_sibling(self):
        src = """def size(xs):
    n = len(xs)
    if n: n += 3
    return n
def twice(xs): return 2*len(xs)"""
        data,s = self.produce("omittrial",[lab.BAD,src])
        self.assertEqual((s["calls"],s["tools"]),(2,4))
        a,b,c = data["attempts"]
        self.assertEqual([v["selected"] for v in [a,b,c]],[1,1,3])
        edge, = events(data,"omission")
        self.assertEqual((edge["active"],edge["source"],edge["line"]),(a["candidate"],b["candidate"],3))
        self.assertEqual(c["trace"]["passed"],[1,2])

    def test_preserve_sibling_and_reserve(self):
        src = """def size(xs):
    n = len(xs)
    if n:
        n -= 4
        n -= 5
        n += 1
        n += 1
    return n
def twice(xs): return 2*len(xs)"""
        data,s = self.produce("omittrial",[lab.BAD,src,src,src,lab.GOOD])
        self.assertEqual(s["calls"],5)
        self.assertTrue(events(data,"omission"))
        self.assertTrue(all(t["selected"]==1 for t in data["attempts"][:-1]))
        self.assertLessEqual(s["tools"],21)
