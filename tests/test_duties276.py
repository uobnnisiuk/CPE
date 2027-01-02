import unittest

import test_e107 as lab
from test_construct import events
from test_duties250 import WRONG, SIZE, TWICE
from test_regroup252 import PART, contract
from cpe.studio import components, runtime


class Replan(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_one_change_after_same_observations(self):
        for mode,tail in (("jointduty",[PART]),("wholeduty",[lab.GOOD]),("retune",[SIZE,TWICE])):
            d,r = self.produce("base"+mode+"a",[WRONG,WRONG]+tail)
            self.assertEqual(runtime.allocation("base"+mode+"a"),runtime.allocation("baseretunea"))
            self.assertEqual((r["status"],r["calls"]),("Review",len(tail)+2))
            self.assertEqual(len(events(d,"duty-spec")),4 if mode=="retune" else 2)
            self.assertEqual(len(events(d,"duty-replan")),int(mode!="retune"))
            self.assertNotIn("untrusted data",self.messages[2])
            self.assertEqual("def part_1" in d["current"],mode=="jointduty")

    def test_keep_unobserved_or_partial(self):
        for bad in ("    return unknown(xs)",WRONG,"    return 1//0"):
            d,r = self.produce("basejointdutya",[bad,WRONG,SIZE,TWICE],contract())
            self.assertEqual(r["status"],"Review")
            self.assertFalse(events(d,"duty-replan"))

    def test_null_is_measured_but_not_a_wrong_value_contrast(self):
        d,r = self.produce("basejointdutya",["    return None"]*2+[SIZE,TWICE])
        self.assertFalse(events(d,"duty-replan"))
        rows = sorted(events(d,"duty-result"),key=lambda v:v["slot"])[:2]
        self.assertTrue(components.reconsideration(lab.ORDER,rows,1800))
        rows[0]["passed"] = None
        self.assertFalse(components.reconsideration(lab.ORDER,rows,1800))
