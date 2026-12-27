import unittest

import test_e107 as lab
from test_replan163 import probe
from test_construct import events
from cpe.studio import runtime, construct


class Restart(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_independent_rebuild_with_facts(self):
        replies = [lab.BAD,probe(),"def twice(xs): return 1","    return 3",probe(),
                   "def twice(xs): return 6",lab.GOOD]
        self.assertEqual(runtime.allocation("replan"),runtime.allocation("rebasefacts"))
        self.produce("replan",replies)
        old = self.messages
        d,r = self.produce("rebasefacts",replies)
        self.assertEqual(self.messages[:-1],old[:-1])
        self.assertTrue(self.messages[-1].startswith(old[-1]))
        facts, = events(d,"restart-evidence")
        self.assertEqual((facts["earlier"]["draft"],facts["selected"]),(3,4))
        self.assertIn('"observed":',self.messages[-1])
        self.assertNotIn("different result",self.messages[-1])
        self.assertNotIn("return 6",self.messages[-1])
        self.assertNotIn("locals",self.messages[-1])
        self.assertEqual((r["calls"],r["status"]),(7,"Review"))

    def test_no_observation_invented(self):
        d,r = self.produce("rebasefacts",[lab.GOOD])
        self.assertEqual(r["calls"],1)
        self.assertFalse(events(d,"restart-evidence"))
        stub = dict(number=4, trace=dict(conditions=[dict(result="unobserved")]))
        self.assertEqual(construct.restart_evidence(stub,None),dict(selected=4,public=[]))

    def test_no_truncated_pair(self):
        huge = ("source",dict(draft=1,runs=[dict(observed="x"*1500)]))
        stub = dict(number=2, trace=dict(conditions=[dict(result="passed")]))
        facts = construct.restart_evidence(stub,huge)
        self.assertNotIn("earlier",facts)
        self.assertEqual(facts["public"],[dict(result="passed")])
