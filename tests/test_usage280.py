import json
import unittest

import test_e107 as lab
from test_construct import events
from test_representation278 import order, LOCAL
from test_duties250 import SIZE,TWICE
from cpe.studio import interventions, runtime

BODY = """    rows = []
    first = xs[0]
    last = xs[-1]
    rows.append(first)
    return rows"""
REPLY = json.dumps(dict(reason="first ignores last",first=5,last=5,replacement="rows.append(last)"))
START = [BODY,TWICE,BODY]
REFUSED = "    return missing(xs)"


class Reading(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_information_and_expense(self):
        costs = []
        for mode in ("editduty","sampleduty"):
            d,r = self.produce("base"+mode+"a",START+[REPLY],order())
            self.assertEqual((r["calls"],r["status"]),(4,"Review"))
            costs.append(r["tools"])
            a,b = d["attempts"]
            self.assertEqual(b["actual"]["changed"],["largest"])
            self.assertEqual(b["sources"]["twice"],a["sources"]["twice"])
            row, = events(d,"read-use")
            self.assertEqual(row["at"],5)
            if mode=="sampleduty":
                self.assertEqual([t["values"]["last"] for t in row["supplied"]],[2,1])
                self.assertIn("Sampled locals",self.messages[3])
            else:
                self.assertEqual(row["supplied"],[])
        self.assertEqual(costs[1]-costs[0],2)

    def test_probe_not_used_as_a_draft(self):
        for bad in ("{}",REPLY.replace("rows.append(last)","rows.append(0)")):
            d,r = self.produce("basesampledutyb",START+[bad,LOCAL],order())
            self.assertEqual(r["status"],"Review")
            self.assertEqual(d["attempts"][-1]["base"],1)
            self.assertEqual(len(events(d,"read-use")),1)
            self.assertNotIn("return {",d["current"])
        self.assertFalse(interventions.before_write("def f(xs): return xs"))

    def test_unjoined_duty_and_surviving_work(self):
        for provisional in (False,True):
            whole = "def size(xs):\n    return 0\ndef twice(xs):\n    return 0"
            if provisional:
                whole = whole.replace("    return 0","    twice = 0\n    return twice",1)
            for result in (TWICE,"    return 0"):
                d,r = self.produce("basereturnworka",[SIZE,REFUSED,REFUSED,whole,result])
                a, = events(d,"return-duty")
                self.assertEqual(a["provisional"],provisional)
                self.assertEqual(r["calls"],5)
                end = d["attempts"][-1]
                self.assertEqual(end["plan"]["target"],"twice")
                self.assertIn("len(xs)",end["units"]["size"])
                if result==TWICE:
                    self.assertEqual(r["status"],"Review")
                elif provisional:
                    self.assertEqual(end["selected"],1)
                else:
                    self.assertIn("len(xs)",d["current"])

    def test_dependencies_and_success(self):
        for whole in (lab.GOOD,lab.BAD):
            d,r = self.produce("basereturnworkb",[SIZE,REFUSED,REFUSED,whole,TWICE])
            self.assertFalse(events(d,"return-duty"))
        self.assertEqual(runtime.allocation("basereturnworkb"),runtime.allocation("baseretuneb"))
