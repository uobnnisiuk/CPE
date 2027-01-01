import copy
import unittest
from unittest.mock import patch

import test_e107 as lab
from test_construct import events
from cpe.studio import reframe, runtime

PART = "    return len(xs), 2*len(xs)"
EMPTY = "def size(xs): return 0\ndef twice(xs): return 0"
UNUSED = "\ndef part_1(xs): return 0"


def contract():
    o = copy.deepcopy(lab.ORDER)
    for a in o["api"]:
        a["tests"].append(dict(args=[[]],expected=0))
    return o


class Regroup(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_rejected_observation_only_informs_retry(self):
        for style in ("regroup","pairwork"):
            mode = "base"+style+"a"
            self.assertEqual(runtime.allocation(mode),runtime.allocation("basereclaima"))
            data,r = self.produce(mode,[lab.BAD+UNUSED,lab.GOOD])
            opportunity, = events(data,"opportunity")
            self.assertEqual(opportunity["supported"],[2])
            self.assertTrue(opportunity["retry"])
            self.assertEqual(self.messages[0],self.messages[1])
            self.assertEqual([t["selected"] for t in data["attempts"]],[1,1,3])
            self.assertFalse(events(data,"duty-spec"))
            self.assertEqual((r["status"],r["calls"]),("Review",2))

    def test_no_positive_does_not_trigger_same_policy(self):
        for first,seen in ((EMPTY+UNUSED,[2]),("not python",[])):
            data,r = self.produce("basepairworkb",[first,"    return len(xs)","    return len(xs)*2"])
            opportunity, = events(data,"opportunity")
            self.assertFalse(opportunity["retry"])
            self.assertEqual(opportunity["observed"],seen)
            self.assertEqual((r["status"],r["calls"]),("Review",3))
            self.assertEqual(len(events(data,"duty-result")),2)

    def test_joint_work_evidence_and_actual_callers(self):
        for style,reply in (("regroup",lab.GOOD),("pairwork",PART)):
            data,r = self.produce("base"+style+"b",[EMPTY,reply],contract())
            anchor, = events(data,"regroup")
            self.assertEqual(anchor["slot"],2)
            self.assertEqual(anchor["evidence"]["failures"],[1,3])
            before,after=data["attempts"]
            self.assertEqual(anchor["evidence"],reframe.shared_case(contract(),before))
            self.assertEqual((r["calls"],r["status"]),(2,"Review"))
            if style=="pairwork":
                for name in ("size","twice"):
                    self.assertEqual(after["trace"]["calls"][name]["uses"],["part_1"])
            self.assertEqual(after["lost"],[])

    def test_keep_a_complete_result(self):
        data,r=self.produce("basepairworkb",[lab.BAD,"    return size(xs)*2"],contract())
        self.assertEqual(r["status"],"Review")
        self.assertFalse(events(data,"regroup"))
        self.assertEqual(data["attempts"][0]["sources"]["size"],data["attempts"][1]["sources"]["size"])

    def test_same_number_is_not_same_input(self):
        o=contract()
        o["api"][1]["tests"][0]["args"]=[[5,4]]
        data,r=self.produce("baseregroupa",[EMPTY,"    return len(xs)","    return len(xs)*2"],o)
        self.assertFalse(events(data,"regroup"))
        self.assertEqual(r["status"],"Review")

    def test_projection_cannot_bypass_normal_check_or_repeat(self):
        data,r=self.produce("basepairworka",[EMPTY,"    return broken(xs)",
                                              "    return len(xs)","    return 2*len(xs)"],contract())
        self.assertEqual(len(events(data,"regroup")),1)
        d=data["attempts"][1]
        self.assertEqual((d["selected"],d["screen"]["checked"]),(1,0))
        self.assertEqual(r["status"],"Review")

    def test_defer_only_with_room(self):
        from cpe.studio import reinvest
        real=reinvest.fits
        with patch.object(reinvest,"fits",lambda c,amount,n: False
                          if len(amount)==4 and n==6 else real(c,amount,n)):
            data,r=self.produce("basepairworkb",[lab.BAD+UNUSED,"    return len(xs)","    return len(xs)*2"])
        self.assertFalse(events(data,"opportunity")[0]["retry"])
        self.assertEqual(r["status"],"Review")
