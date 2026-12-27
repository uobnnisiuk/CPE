"""The evidence behind a probe restriction is public. Its results are never answers."""
from copy import deepcopy
import json
import unittest

import test_e107 as lab
from test_construct import events
from test_replan163 import probe
from cpe.studio import runtime,construct


class InputExample(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_uniform_mixed_empty(self):
        order = deepcopy(lab.ORDER)
        self.assertIs(construct.sample_kind(order,["size"]),int)
        order["api"][0]["tests"][0]["args"][0]=["x"]
        self.assertIs(construct.sample_kind(order,["size"]),str)
        self.assertIsNone(construct.sample_kind(order,["size","twice"]))
        order["api"][0]["tests"][0]["args"][0]=[]
        self.assertIsNone(construct.sample_kind(order,["size"]))

    def test_no_parsing_a_string_as_an_integer_list(self):
        wrong = json.dumps(dict(change=["[1,2,3]"],prediction="compare",scope="local"))
        d,r=self.produce("testinput",[lab.BAD,wrong,"    return 2*size(xs)"])
        self.assertFalse(events(d,"measurement"))
        self.assertEqual(r["status"],"Review")
        self.assertIsNone(events(d,"intervention")[0]["plan"])

    def test_identical_template_and_downstream_path(self):
        self.assertEqual(runtime.allocation("testinput"),runtime.allocation("replan"))
        replies = [lab.BAD,probe(),lab.GOOD]
        a,_=self.produce("replan",replies)
        messages=self.messages
        b,_=self.produce("testinput",replies)
        self.assertEqual(messages,self.messages)
        self.assertEqual(a["current"],b["current"])
        self.assertEqual(len(events(b,"measurement")),4)
        self.assertTrue(events(b,"scope")[0]["admitted"])
        _,s=self.produce("testinput",[lab.GOOD])
        self.assertEqual(s["calls"],1)
