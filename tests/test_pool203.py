import json
import unittest

import test_e107 as lab
from test_construct import events
from test_emission202 import ORDER
from cpe.studio import pool, instruments

BASE = ("def sums(xs): return []\n"
        "def indices(xs): return [i for i,x in enumerate(xs) if x<0]")
SUM = dict(init=["n = 0"],event=["n += x","sums_list.append(n)"])
BOTH = dict(SUM,event=SUM["event"]+["if x < 0:","    indices_list.append(i)"])


class Pool(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_connect(self):
        d,r = self.produce("basepoola",[BASE,json.dumps(SUM)],ORDER)
        self.assertEqual((r["status"],r["calls"]),("Review",2))
        self.assertEqual(events(d,"combination"),[dict(base=1,donor=2)])
        a,b,c = d["attempts"]
        self.assertEqual(b["selected"],1)
        self.assertEqual(c["plan"]["route"],"combination")
        self.assertEqual(c["units"]["indices"],a["units"]["indices"])
        for name in ("sums","part_1"):
            self.assertEqual(c["units"][name],b["units"][name])
        self.assertIsNone(pool.combine(ORDER,c,b))

    def test_stop_at_first(self):
        source = pool.render(ORDER,pool.parse(ORDER,json.dumps(BOTH)))
        d,r = self.produce("basepoolb",[source],ORDER)
        self.assertEqual((r["status"],r["calls"]),("Review",1))
        self.assertFalse(events(d,"scan"))

    def test_no_extra_combination(self):
        d,r = self.produce("basepoolb",[BASE,json.dumps(BOTH)],ORDER)
        self.assertEqual((r["status"],r["calls"]),("Review",2))
        self.assertFalse(events(d,"combination"))

    def test_dependencies_and_schema(self):
        for bad in (dict(init="n=0",event=[]),dict(SUM,event=["a\nb"]),dict(SUM,event=[False])):
            self.assertIsNone(pool.parse(ORDER,json.dumps(bad)))
        d,_ = self.produce("basepoolb",[BASE,json.dumps(SUM)],ORDER)
        a,b,_ = d["attempts"]
        a["trace"]["calls"]["indices"]["uses"] = ["sums"]
        self.assertIsNone(pool.combine(ORDER,a,b))
        a["trace"]["calls"]["indices"]["uses"] = []
        a["units"]["part_1"] = "def part_1(xs): return 0"
        self.assertIsNone(pool.combine(ORDER,a,b))
