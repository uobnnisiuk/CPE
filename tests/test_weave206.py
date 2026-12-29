import unittest

import test_e107 as lab
from test_construct import events
from cpe.studio import runtime


class Weave(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_reject_whole_keep_consumer(self):
        # The donor fails both APIs. The consumer improves only with a changed dependency.
        donor = lab.GOOD.replace("return len(xs)", "return 0")
        replies = [lab.BAD, "def twice(xs): return 1", "def twice(xs): return 1", lab.BAD, donor]
        d,r = self.produce("baseweavea",replies)
        self.assertEqual((r["status"], r["calls"]),("Review",5))
        self.assertEqual(d["attempts"][4]["trace"]["passed"],[])
        self.assertEqual(d["attempts"][5]["text"].strip(),lab.GOOD.replace("\n","\n\n"))
        probe, = events(d,"salvage")
        self.assertEqual(probe["edit"]["kind"],"rebind")
        self.assertEqual(probe["edit"]["providers"],["size"])
        self.assertEqual(probe["inputs"][1],5)

    def test_keep_completed_product(self):
        d,r = self.produce("baseweaveb",[lab.GOOD])
        self.assertEqual(r["status"],"Review")
        self.assertEqual(len(d["attempts"]),1)
        self.assertFalse(events(d,"salvage"))
        self.assertEqual(runtime.allocation("baseweaveb"),runtime.allocation("baseunitb"))

    def test_no_inference_to_change_provider(self):
        bad = lab.BAD.replace("return len(xs)", "return 0")
        d,r = self.produce("baseweaveb",[bad]*5)
        self.assertEqual(r["calls"],5)
        self.assertFalse(events(d,"salvage"))
