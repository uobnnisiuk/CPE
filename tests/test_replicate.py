import unittest

import test_e107 as lab
from test_construct import events


class Replicate(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_easy(self):
        for mode in ["retrywhole", "isolateunit"]:
            data, r = self.produce(mode,[lab.GOOD])
            self.assertEqual((r["status"],r["calls"]),("Review",1))
            self.assertFalse(events(data,"scope"))

    def test_fresh(self):
        for mode, replacement, unit in [("retrywhole",lab.GOOD,None),
                                        ("isolateunit","    return 2*size(xs)","twice")]:
            data, r = self.produce(mode,[lab.BAD,replacement])
            self.assertEqual(r["status"],"Review")
            a,b = data["attempts"]
            self.assertEqual(events(data,"scope")[0]["unit"],unit)
            self.assertNotIn("1*size",self.messages[1])
            self.assertEqual(a["sources"]["size"]==b["sources"]["size"],bool(unit))
            self.assertEqual(b["added"],[2])

    def test_lost_scope_and_stall(self):
        data, r = self.produce("isolateunit",[lab.BAD,"    return 4\ndef size(xs): return 99",
                                               "    return 0",lab.GOOD])
        self.assertEqual(r["status"],"Review")
        self.assertEqual([i["unit"] for i in sorted(events(data,"scope"), key=lambda v: v["stalled"])],["twice","twice",None])
        self.assertEqual(data["attempts"][1]["selected"],1)

    def test_fix_producer_before_consumer(self):
        data, r = self.produce("isolateunit",[lab.GOOD.replace("len(xs)","0"),"    return len(xs)"])
        self.assertEqual(r["status"],"Review")
        self.assertEqual(events(data,"scope")[0]["unit"],"size")
        self.assertEqual(data["attempts"][-1]["added"],[1,2])

    def test_no_progress(self):
        data,r = self.produce("retrywhole",[lab.BAD]*5)
        self.assertEqual(r["calls"],5)
        self.assertEqual(len(data["attempts"]),5)


class Assembly(unittest.TestCase):
    produce = lab.LabIntegration.produce
    model = '{"first":"size","agreement":"same items","method":"twice calls size"}'

    def test_before_any_executable_layout(self):
        data,r = self.produce("assembleunits",["invalid",self.model,"    return len(xs)",
                                              "    return 2*size(xs)"])
        self.assertEqual(r["status"],"Review")
        self.assertEqual(len(data["attempts"]),2)
        self.assertEqual(events(data,"composition")[0]["units"],["size","twice"])

    def test_revise_only_remaining_failure(self):
        data,r = self.produce("assembleunits",["invalid",self.model,"    return len(xs)",
                                              "    return 0","    return 2*size(xs)"])
        self.assertEqual(r["calls"],5)
        self.assertEqual(r["status"],"Review")
        _,a,b=data["attempts"]
        self.assertEqual(a["sources"]["size"],b["sources"]["size"])

    def test_no_model_on_public_success(self):
        _,r = self.produce("assembleunits",[lab.GOOD])
        self.assertEqual(r["calls"],1)

    def test_bad_plan_and_bad_sibling(self):
        data,r = self.produce("assembleunits",[lab.BAD,"{}", "    return 1\ndef size(xs): return 8",
                                                "    return 2*size(xs)"])
        self.assertEqual(r["status"],"Review")
        self.assertEqual(data["attempts"][1]["selected"],1)
