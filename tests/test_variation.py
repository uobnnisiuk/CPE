import json
import unittest

import test_e107 as lab
from test_reinvest import ARG, NEW
from cpe.plant import Halt
from cpe.studio import runtime, variation

PLAN = dict(activity="test",question="How does length change?",inputs="integers",
               original="[1,2]",contrast="[1]",challenge="[3,4,5]")
RUN = json.dumps(PLAN)
READ = json.dumps(dict(issue="No error",decision="keep"))
BUILD = "    return len(xs)"


class Variation(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_inputs_owned_by_model(self):
        for invalid in ("[]","[[]]", "true","null","999","[20000000]","[true]","x"):
            self.assertFalse(variation.conditions(dict(PLAN,original=invalid)))
        self.assertEqual(variation.conditions(dict(PLAN,contrast=PLAN["original"])),[[1,2],[3,4,5]])
        self.assertFalse(variation.conditions(dict(PLAN,challenge="[1,2]",contrast="[1,2]")))

    def test_direct_cases_can_skip(self):
        data,stats=self.produce("varylab",[lab.ANSWER,json.dumps(dict(PLAN,activity="skip")),READ],ARG)
        self.assertEqual(stats["tools"],2)
        self.assertEqual(data["first"],data["current"])
        self.assertEqual(runtime.allocation("openlab"),runtime.allocation("varylab"))
        with self.assertRaises(Halt):
            self.produce("varylab",[lab.GOOD])

    def test_inputs_and_outputs_bound(self):
        data,stats=self.produce("varylab",[lab.ANSWER,RUN,BUILD,NEW,READ],ARG)
        self.assertEqual(stats["tools"],6)
        self.assertIn('"measured":3,"xs":[3,4,5]',self.messages[3])
        self.assertNotIn(lab.ANSWER,self.messages[3])
        self.assertEqual(data["current"],NEW+"\n")

    def test_withhold_incomplete_or_textual_series(self):
        for code in ('    return "an untested sentence about the whole request"',
                     '    return xs[1]', '    import os'):
            data,stats=self.produce("varylab",[lab.ANSWER,RUN,code,RUN,BUILD,NEW,READ],ARG)
            self.assertEqual(stats["status"],"Review")
            self.assertIn("Previous attempt failed",self.messages[3])
            self.assertNotIn(code,self.messages[5])
            series=[n["value"] for n in data["trial_graph"]["nodes"].values()
                    if n["kind"]=="contrast-series"]
            self.assertCountEqual([s["complete"] for s in series],[False,True])

    def test_format_and_correction_stay_in_same_budget(self):
        data,stats=self.produce("varylab",["Too short",RUN,BUILD,"Short",NEW,
                  json.dumps(dict(issue="Reconsider",decision="revise")),"Short"],ARG)
        self.assertIn("format error",self.messages[4])
        self.assertEqual(data["current"],NEW+"\n")
        self.assertEqual(stats["tools"],8)
