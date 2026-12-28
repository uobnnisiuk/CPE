import unittest

import test_e107 as lab
from cpe.studio import experience, runtime
from test_construct import events


class Transfer(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_common_draft(self):
        for seed in "ab":
            first = {}
            for style in ("alone","guide","unit","prep"):
                arm = "base"+style+seed
                self.assertEqual(runtime.allocation(arm),runtime.allocation("baseunita"))
                data,r = self.produce(arm,[lab.GOOD])
                self.assertEqual((r["calls"],r["status"]),(1,"Review"))
                first[style] = self.messages[0]
                evidence = events(data,"preparation")
                if style in ("guide","prep"):
                    self.assertEqual(len(evidence),1)
                    self.assertIn(experience.SCAN_REVIEW,str(evidence))
                else:
                    self.assertFalse(evidence)
            self.assertEqual(first["alone"],first["unit"])
            self.assertEqual(first["guide"],first["prep"])
            self.assertEqual(first["guide"],experience.SCAN["advice"]+"\n"+first["unit"])

    def test_retry_and_repair(self):
        for mode in ("basealoneb","baseguideb"):
            data,t = self.produce(mode,[lab.BAD]*4+[lab.GOOD])
            self.assertEqual(len(set(self.messages)),1)
            self.assertEqual((t["calls"],t["status"]),(5,"Review"))
        data,t = self.produce("baseprepa",[lab.BAD,"    return 2*size(xs)"])
        self.assertEqual((t["calls"],t["status"]),(2,"Review"))
        self.assertNotEqual(*self.messages)
        self.assertTrue(all(m.startswith(experience.SCAN["advice"]+"\n") for m in self.messages))

    def test_budget(self):
        data,t = self.produce("baseguidea",[lab.BAD]*5)
        self.assertEqual((t["calls"],t["status"]),(5,"Blocked"))
