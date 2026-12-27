import unittest

import test_e107 as lab
from test_construct import events
from cpe.studio import runtime


class ExtendedTrial(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_matched_whole_attempts_and_fresh_restart(self):
        self.assertEqual(runtime.allocation("renewlong"),runtime.allocation("comparelong"))
        retries = [lab.BAD.replace("1*", str(n)+"*") for n in range(3,18)]
        replies = [lab.BAD,*retries]
        _, ordinary = self.produce("renewlong", replies)
        old = self.messages
        data, comparison = self.produce("comparelong", replies)
        self.assertEqual(ordinary["calls"],16)
        self.assertEqual(comparison["calls"],16)
        self.assertEqual([i+1 for i,(a,b) in enumerate(zip(old,self.messages)) if a==b],
                         [1,2,5,8,11,14])
        self.assertEqual(len(events(data,"comparison")),10)

    def test_mixed_change_shown_even_at_restart(self):
        mixed = lab.GOOD.replace("len(xs)", "0").replace("2*size(xs)","4")
        d,r = self.produce("comparelong", [lab.BAD, lab.BAD, lab.BAD.replace("1*","3*"), mixed, lab.GOOD])
        self.assertEqual(d["attempts"][3]["selected"],3)
        self.assertIn('"passed_proposed":[2]', self.messages[4])
        self.assertEqual((r["status"],r["calls"]),("Review",5))

    def test_repeated_version_stops_as_before(self):
        for mode in ("renewlong","comparelong"):
            d,r = self.produce(mode,[lab.BAD]*4)
            self.assertEqual((r["calls"],d["stop"]),(4,"repeated product"))
