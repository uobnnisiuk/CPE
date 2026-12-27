import unittest

import test_e107 as lab
from test_construct import events
from cpe.studio import runtime
from cpe.studio.construct import transfers


class Transfer(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_reuse(self):
        draft = "def size(xs): return len(xs)\ndef twice(xs): return 1"
        data,r = self.produce("usecurrent",[draft,"    return 2 * size(xs)"])
        event, = events(data,"available")
        self.assertEqual(event["samples"],[dict(function="size",input=[[1,2]],observed=2,required=4)])
        self.assertEqual(event["providers"]["size"],data["attempts"][1]["sources"]["size"])
        self.assertEqual((r["calls"],r["status"]),(2,"Review"))
        self.assertIn("shared state or rule",self.messages[-1])

    def test_no_prior_overhead(self):
        d,r = self.produce("usecurrent",["def extra(xs): return xs",lab.GOOD])
        messages = self.messages
        self.produce("isolateunit",["def extra(xs): return xs",lab.GOOD])
        self.assertEqual(messages,self.messages)
        self.assertEqual(runtime.allocation("usecurrent"),runtime.allocation("isolateunit"))
        self.assertFalse(events(d,"available"))
        self.assertEqual(r["status"],"Review")

    def test_independent_after_failure(self):
        d,r = self.produce("usecurrent",[lab.BAD,"    return 0","    return len(xs)*2"])
        self.assertEqual(len(events(d,"available")),1)
        self.assertNotIn("shared state or rule",self.messages[-1])
        self.assertEqual(r["status"],"Review")

    def test_ready(self):
        d,r = self.produce("usecurrent",[lab.GOOD])
        self.assertEqual(r["calls"],1)
        self.assertFalse(events(d,"available"))

    def test_typed_input(self):
        for args in ([[True,2]],[[2,1]]):
            self.assertEqual(transfers(lab.ORDER,("twice",[dict(args=args,expected=4)],["size"])),[])
