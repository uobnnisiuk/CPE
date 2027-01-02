import unittest
import test_e107 as lab
from test_construct import events
from test_duties250 import SIZE,TWICE,WRONG
from test_expose264 import DELETE
from cpe.studio import runtime


class Remainder(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_recovered_is_not_adopted_and_does_not_trigger_a_retry(self):
        self.assertEqual(runtime.allocation("baseremaindera"),runtime.allocation("basepairworka"))
        data,r = self.produce("baseremaindera",[DELETE,WRONG,TWICE])
        refused,observed,linked = data["attempts"]
        self.assertEqual((refused["screen"]["checked"],observed["selected"]),(0,1))
        self.assertFalse(events(data,"opportunity")[0]["retry"])
        self.assertFalse(events(data,"notice"))
        self.assertEqual(events(data,"duty-carry")[0]["target"],"size")
        self.assertEqual([d["target"] for d in events(data,"duty-spec")],["twice"]*2)
        self.assertEqual(linked["units"]["size"],observed["units"]["size"])
        self.assertEqual((linked["screen"]["checked"],r["calls"],r["status"]),(2,3,"Review"))

    def test_keep_first_missing_call_and_map_local_ids(self):
        text = DELETE.replace("return len(xs)","return 0").replace("def twice(xs):\n    return 0",
                                                               "def twice(xs):\n    return 2*len(xs)")
        _,_ = self.produce("basepairworkb",[text,SIZE,TWICE])
        original = list(self.messages)
        data,r = self.produce("baseremainderb",[text,SIZE])
        self.assertEqual(self.messages,original[:2])
        self.assertEqual(events(data,"duty-carry")[0]["public"],[2])
        self.assertEqual((r["calls"],r["status"]),(2,"Review"))

    def test_skip_unresolved_dependencies(self):
        text = DELETE.replace("return len(xs)","return 1").replace("return 0","return 4*size(xs)")
        data,r = self.produce("baseremaindera",[text,SIZE,TWICE])
        self.assertEqual(data["attempts"][1]["trace"]["passed"],[2])
        self.assertFalse(events(data,"duty-carry"))
        self.assertEqual(r["calls"],3)

    def test_existing_retry_and_completed_recovery_take_precedence(self):
        for text in (lab.BAD+"\ndef part_1(xs): return xs",DELETE.replace("return 0","return 2*len(xs)")):
            data,r = self.produce("baseremaindera",[text,lab.GOOD])
            self.assertEqual(r["status"],"Review")
            self.assertEqual(r["calls"],2 if "part_1" in text else 1)
            self.assertFalse(events(data,"duty-carry"))
