import json
import unittest

import test_e107 as lab
from test_construct import events
from test_design import ORDER, RIGHT, WRONG
from test_finite import AXES
from test_ground import TEST
from test_refine import NOTES
from test_relations152 import GROUPS, A, B


class SharedDesign(unittest.TestCase):
    produce = lab.LabIntegration.produce
    plan = dict(json.loads(GROUPS),common="provisional rule",frame="conditional effect")

    def run_parts(self,*codes,plan=None):
        return self.produce("sharedcase",[WRONG,NOTES,AXES,json.dumps(plan or self.plan),*codes],ORDER)

    def test_reuse_with_local_failure(self):
        data,r = self.run_parts(A,"return False",B)
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))
        self.assertCountEqual([v["index"] for v in events(data,"relation-unit")],[0,1,1])
        for prompt in self.messages[-3:]:
            self.assertIn(self.plan["common"],prompt)
            self.assertIn(self.plan["frame"],prompt)

    def test_reset(self):
        data,r = self.run_parts("return False","return False",TEST)
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))
        self.assertEqual(len(events(data,"relation-unit")),2)
        self.assertNotIn(self.plan["common"],self.messages[-1])
        self.assertNotIn("return False",self.messages[-1])

    def test_unsuitable_partition(self):
        for value in (17,"<|","a"*651):
            data,r = self.run_parts(TEST,plan=dict(self.plan,frame=value))
            self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))
            self.assertFalse(events(data,"partition"))

    def test_given(self):
        data,r = self.produce("sharedcase",[RIGHT,NOTES.replace("solve","given")],ORDER)
        self.assertEqual(r["calls"],2)
        self.assertFalse(events(data,"partition"))
