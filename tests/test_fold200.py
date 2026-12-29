import json
import unittest

import test_e107 as lab
from test_construct import events
from cpe.studio import bindings
from cpe.studio.instruments import incident


MODEL = dict(init="n = 0", event="n += 1", finish="result_1 = n\nresult_2 = 2*n")
FAIL = dict(MODEL,event="n += 2")


class FoldWork(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_first_and_trim(self):
        for text in (lab.GOOD,lab.GOOD+"\ndef part_1(xs): return 0"):
            data,r = self.produce("basefolda",[text])
            self.assertEqual((r["status"],r["calls"]),("Review",1))
            self.assertFalse(events(data,"scan"))
            self.assertEqual(data["current"],lab.GOOD+"\n")

    def test_length_only(self):
        source = bindings.render(lab.ORDER,dict(MODEL,init="n = len(xs)",event="pass"))
        self.assertEqual(incident(lab.ORDER,source)["verdict"],"Pass")
        self.assertIsNone(bindings.render(lab.ORDER,dict(MODEL,init="n = len(xs) + xs[0]")))

    def test_scan(self):
        data,r = self.produce("basefoldb",[lab.BAD,json.dumps(MODEL)])
        self.assertEqual((r["status"],r["calls"]),("Review",2))
        self.assertEqual(events(data,"scan")[0]["status"],"test")
        self.assertEqual(data["current"],bindings.render(lab.ORDER,MODEL))

    def test_revision_from_fork(self):
        data,r = self.produce("basefolda",[lab.BAD,json.dumps(FAIL),
                 json.dumps(dict(slot="event",replacement=MODEL["event"]))])
        self.assertEqual((r["status"],r["calls"]),("Review",3))
        self.assertIn("actual=4",self.messages[2])
        self.assertEqual(data["attempts"][1]["selected"],1)
        self.assertEqual(data["current"],bindings.render(lab.ORDER,MODEL))

    def test_return_to_local(self):
        for slot,outcome in ((FAIL["event"],"repeat"),("return 0","invalid"),("n += 3","test")):
            data,r = self.produce("basefoldb",[lab.BAD,json.dumps(FAIL),
                     json.dumps(dict(slot="event",replacement=slot)),"    return 2*size(xs)"])
            self.assertEqual((r["status"],r["calls"]),("Review",4))
            self.assertEqual({row["status"] for row in events(data,"scan")},{"test",outcome})
            self.assertEqual(len(data["attempts"]),4 if outcome=="test" else 3)
