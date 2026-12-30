import unittest
import test_e107 as lab
from test_construct import events
from cpe.studio import experience, runtime


class Generation(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_arms_and_early_stop(self):
        first = {}
        for style in ("unit","alone","modeltest","informedtest","informedunit"):
            arm = "base"+style+"a"
            self.assertEqual(runtime.allocation(arm),runtime.allocation("baseunita"))
            d,t = self.produce(arm,[lab.GOOD])
            first[style], = self.messages
            self.assertFalse(events(d,"check-source"))
            self.assertEqual(t["calls"],1)
        self.assertEqual(first["unit"],first["modeltest"])
        self.assertEqual(first["unit"],first["alone"])
        self.assertEqual(first["informedtest"],first["informedunit"])
        self.assertEqual(first["informedtest"],experience.VERIFY["advice"]+"\n"+first["alone"])

    def test_recheck_linked_product(self):
        d,t = self.produce("baseinformedtestb",[lab.BAD,"    return 2*len(xs)"])
        self.assertTrue(all(m.startswith(experience.VERIFY["advice"]) for m in self.messages))
        self.assertNotIn("tests",self.messages[1])
        self.assertNotIn("1*size",self.messages[1])
        self.assertEqual(t["calls"],2)
        self.assertEqual(t["status"],"Review")
        self.assertEqual(events(d,"check-result")[0]["outcome"],"consistent")
        self.assertTrue(events(d,"check-use")[0]["adopted"])
        self.assertEqual(d["attempts"][-1]["actual"]["changed"],["twice"])

    def test_revoke_oracle_then_repair(self):
        for body,why in [("    return True","contradiction"),("    return 1/0","unavailable")]:
            d,t = self.produce("basemodeltesta",[lab.BAD,body,"    return 2*size(xs)"])
            self.assertEqual(t["status"],"Review")
            self.assertEqual(events(d,"check-result")[0]["outcome"],why)
            self.assertEqual("model_returned" in self.messages[-1],why=="contradiction")
            self.assertFalse(events(d,"check-use"))
            self.assertEqual(len(d["attempts"]),2)

    def test_shortest_label_first_and_abort(self):
        a,b = lab.ORDER["api"]
        o = dict(lab.ORDER,api=[a,dict(b,tests=b["tests"]+[dict(args=[[]],expected=0)])])
        d,_ = self.produce("basemodeltesta",[lab.BAD,"    return False","    return 2*size(xs)"],o)
        outcome, = events(d,"check-result")
        self.assertEqual((outcome["checked"],outcome["outcome"]),([2],"contradiction"))

    def test_model_cannot_replace_two_definitions(self):
        d,t = self.produce("basemodeltestb",[lab.BAD,"    return 2*len(xs)\ndef part_1(xs): return xs",
                                         "    return 2*size(xs)"])
        self.assertFalse(events(d,"check-use")[0]["adopted"])
        self.assertEqual(t["status"],"Review")
        self.assertEqual(d["attempts"][1]["selected"],1)

    def test_matching_control(self):
        d,r = self.produce("baseinformedunita",[lab.BAD,"    return 2*size(xs)"])
        self.assertEqual((r["calls"],r["status"]),(2,"Review"))
        self.assertTrue(all(m.startswith(experience.VERIFY["advice"]) for m in self.messages))
        self.assertFalse(events(d,"check-result"))

    def test_exhaustion(self):
        d,r = self.produce("basemodeltestb",[lab.BAD,"  return 1","  return 1","  return 1",lab.BAD])
        self.assertEqual((r["calls"],r["status"]),(5,"Blocked"))
        self.assertEqual(len(events(d,"check-source")),1)
        self.assertEqual(sum("model_returned" in m for m in self.messages),1)
