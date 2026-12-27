from copy import deepcopy
import unittest

import test_e107 as lab
from test_construct import events
from cpe.studio import construct, runtime


class CompareTrial(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_first_repair_and_limit_match(self):
        self.assertEqual(runtime.allocation("comparetrial"), runtime.allocation("isolateunit"))
        replies = [lab.BAD, "    return 3", "    return 0", lab.BAD, lab.GOOD]
        a, _ = self.produce("isolateunit", replies)
        prior = self.messages
        b, stats = self.produce("comparetrial", replies)
        self.assertEqual(stats["calls"], 5)
        self.assertEqual(self.messages[:2], prior[:2])
        self.assertEqual(b["current"], a["current"])
        self.assertIn("actual=3", self.messages[2])
        self.assertIn("actual=2", self.messages[2])
        self.assertEqual(len(events(b, "comparison")), 3)

    def test_evidence_from_rejected_candidate_does_not_install_it(self):
        order = deepcopy(lab.ORDER)
        order["api"][1]["tests"].append(dict(args=[[3]], expected=2))
        draft = lab.BAD.replace("1*size(xs)", "2")
        d, r = self.produce("comparetrial", [draft,"    return 4","    return 2*size(xs)"], order)
        before, rejected, after = d["attempts"]
        self.assertEqual((rejected["added"],rejected["lost"],rejected["selected"]), ([2],[3],1))
        evidence, = events(d, "comparison")
        self.assertEqual(evidence["active"], before["candidate"])
        self.assertIn('"passed_proposed":[1,2]', self.messages[2])
        self.assertIn('"passed_before":[1,3]', self.messages[2])
        self.assertIn("return 4", self.messages[2])
        self.assertEqual(after["sources"]["size"],before["sources"]["size"])
        self.assertEqual(r["status"],"Review")

    def test_rejected_format_is_not_observed_loss(self):
        d,_ = self.produce("comparetrial", [lab.BAD,"   bad syntax","    return size(xs)*2"])
        a,b,_ = d["attempts"]
        rows = construct.comparison(a,b)["observations"]
        self.assertEqual([x["proposed"] for x in rows],["unobserved"]*2)
        self.assertEqual(b["selected"],1)

    def test_no_work_after_public_success(self):
        d,r = self.produce("comparetrial", [lab.GOOD])
        _,control = self.produce("isolateunit", [lab.GOOD])
        self.assertEqual((r["calls"],r["tools"]), (1,control["tools"]))
        self.assertFalse(events(d,"comparison"))
