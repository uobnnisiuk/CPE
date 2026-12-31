import copy
import unittest

import test_e107 as lab
from test_construct import events
from test_relations237 import request, BAD, GOOD, READY, PAIRS, FINISH
from cpe.studio import branching, reframe, runtime


class Choice(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_first_success_and_recovery_are_unchanged(self):
        for block in "ab":
            mode = "basereframe"+block
            self.assertEqual(runtime.allocation(mode),runtime.allocation("basealone"+block))
            for body in (GOOD,GOOD+"\ndef part_1(xs): return xs"):
                control,c = self.produce("basereclaim"+block,[body],request())
                prompts = self.messages.copy()
                d,s = self.produce(mode,[body],request())
                self.assertEqual(d["current"],control["current"])
                self.assertEqual(self.messages,prompts)
                self.assertEqual((s["status"],s["calls"],s["tools"]),("Review",1,c["tools"]))
                self.assertFalse(events(d,"viewpoint"))

    def test_no_anchor_releases_the_prior_target(self):
        d,s = self.produce("basereframea",[BAD,GOOD],request())
        decision, = sorted(events(d,"viewpoint"),key=lambda p:p["slot"])
        self.assertEqual((decision["slot"],decision["action"]),(2,"independent"))
        self.assertEqual(self.messages[0],self.messages[1])
        self.assertEqual(s["status"],"Review")

    def test_only_recurring_local_evidence_changes_the_method(self):
        live = READY+"\n"+PAIRS
        d,s = self.produce("basereframea",[live,PAIRS,GOOD],request())
        first,second = sorted(events(d,"viewpoint"),key=lambda p:p["slot"])
        self.assertEqual((first["action"],second["action"]),("local","independent"))
        self.assertEqual(second["sources"],[1,2])
        self.assertEqual(self.messages[0],self.messages[2])
        self.assertEqual(d["attempts"][1]["sources"]["trays"],d["attempts"][0]["sources"]["trays"])
        self.assertEqual(s["calls"],3)

    def test_keep_work_when_failure_changes(self):
        d,s = self.produce("basereframea",[READY+"\n"+PAIRS,
            "def pairs(xs): return [0 for x in xs]",FINISH],request())
        self.assertEqual([p["action"] for p in events(d,"viewpoint")],["local","local"])
        self.assertEqual(s["status"],"Review")

    def test_common_input_not_equal_row_numbers_and_no_authority(self):
        order = request()
        order["api"][1]["tests"].reverse()
        # Use a real mismatching provider, with its existing consumer.
        bad = READY.replace("(x + 2) // 3","(x + 2) // 3 if x < 23 else 0")+"\n"+FINISH
        d,s = self.produce("basereframea",[bad,"# unsupported\n"+bad,bad.splitlines()[0],GOOD],order)
        a,b,c = sorted(events(d,"viewpoint"),key=lambda p:p["slot"])
        self.assertEqual(a["action"],"observed")
        self.assertEqual(a["contrast"],dict(failed=[2,7],passed=[1,8]))
        self.assertTrue(self.messages[1].startswith(branching.instructions(order)["text"]))
        self.assertNotIn(bad,self.messages[1])
        self.assertEqual((b["action"],c["action"]),("local","independent"))
        self.assertEqual((s["status"],s["calls"]),("Review",4))
        self.assertNotEqual(d["attempts"][1]["screen"]["verdict"],"Pass")
        other = copy.deepcopy(order)
        for t in other["api"][1]["tests"]:
            t["args"] = [[17]]
        self.assertIsNone(reframe.joint(other,d["attempts"][0]))
