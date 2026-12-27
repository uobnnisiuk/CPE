import json
import unittest
import test_e107 as lab
from cpe.studio import runtime
from test_design import ORDER, WRONG, RIGHT
from test_construct import events
from test_refine import NOTES, EXACT


class Effective(unittest.TestCase):
    produce = lab.LabIntegration.produce
    mapped = json.dumps(dict(json.loads(NOTES),changes="obsolete count"))

    def test_projection(self):
        for mode,notes in (("translate",NOTES),("effective",self.mapped)):
            d,r = self.produce(mode,[WRONG,notes,EXACT],ORDER)
            self.assertEqual(json.loads(d["current"]),json.loads(RIGHT))
            self.assertNotIn("obsolete count",self.messages[2])
            self.assertIn("both four",self.messages[2])
            self.assertEqual(events(d,"interpretation")[0]["notes"],json.loads(NOTES))
            if mode=="translate":
                direct = self.messages
            else:
                self.assertEqual(self.messages[2:],direct[2:])
                self.assertEqual(events(d,"revision-scope")[0]["analysis"]["changes"],"obsolete count")
        self.assertEqual(runtime.allocation("translate"),runtime.allocation("effective"))

    def test_no_change(self):
        d,r = self.produce("effective",[RIGHT,self.mapped,EXACT],ORDER)
        self.assertEqual(len(d["attempts"]),1)
        self.assertFalse(events(d,"installation"))

    def test_given(self):
        d,r = self.produce("effective",[RIGHT,self.mapped.replace("solve","given")],ORDER)
        self.assertEqual(r["calls"],2)
        self.assertFalse(events(d,"formulation"))
