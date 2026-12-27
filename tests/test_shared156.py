import json
import unittest
import test_e107 as lab
from test_modeling import ORDER, NEW, nodes
from test_use import decide
from cpe.studio import runtime


def proposal(anchor="Short memo."):
    return json.dumps(dict(question="What applies?",method="direct",anchor=anchor,
                           applies="Only one case.",outside="Other cases stay unchanged."))


class Frame(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_transfer(self):
        d,r=self.produce("sharedtext",[lab.ANSWER,proposal(),decide("replace"),
                                       NEW,decide("ready")],ORDER)
        self.assertNotIn(lab.ANSWER,self.messages[1])
        for i in (2,3,4):
            self.assertIn("Only one case.",self.messages[i])
        self.assertEqual(d["current"],NEW+"\n")
        self.assertNotIn(lab.ANSWER,self.messages[-1])
        self.assertEqual(nodes(d,"rule-source")[0]["matched"],["memo.md"])

    def test_no_unsupported(self):
        d,r=self.produce("sharedtext",[lab.ANSWER,proposal("Long memo."),decide("ready")],ORDER)
        self.assertEqual(r["calls"],3)
        self.assertEqual(nodes(d,"rule-source")[0]["matched"],[])
        self.assertNotIn("Only one case.",self.messages[-1])

    def test_ambiguous(self):
        order=dict(ORDER,files={"a.md":"Short memo.","b.md":"Short memo."})
        d,r=self.produce("sharedtext",[lab.ANSWER,proposal(),decide("ready")],order)
        self.assertEqual(len(nodes(d,"rule-source")[0]["matched"]),2)
        self.assertNotIn("Only one case.",self.messages[-1])
        self.assertEqual(runtime.allocation("sharedtext"),runtime.allocation("outcome"))
