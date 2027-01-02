from copy import deepcopy
import unittest

import test_e107 as lab
from test_construct import events
from cpe.studio import runtime,shape


def order():
    o = deepcopy(lab.ORDER)
    o["api"][0].update(name="largest",purpose="Maximum in a singleton list",
        tests=[dict(args=[[1,i]],expected=[i]) for i in (1,2)])
    o["api"][1].update(tests=[dict(args=[[1,i]],expected=4) for i in (1,2)])
    o["request"] = "Maximum and twice size. Nonempty lists."
    return o


# Deliberate failure with an informative exact collision. Fake equipment only.
START = ["    return [xs[0]]","    return 2*len(xs)","    return [1]"]
LOCAL = "    return [max(xs)]"


class Representation(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_scope_and_unmodified_peer(self):
        start = START
        for arm,ans in (("viewduty","    return sorted(xs, reverse=True)"),("readduty",LOCAL)):
            mode = "base"+arm+"a"
            self.assertEqual(runtime.allocation(mode),runtime.allocation("baseretunea"))
            d,r = self.produce(mode,start+[ans],order())
            self.assertEqual((r["calls"],r["status"]),(4,"Review"))
            proof, = events(d,"distinction")
            self.assertEqual((proof["keep"],proof["same_result"]),("twice",[1]))
            a,b = d["attempts"]
            self.assertEqual(a["units"]["twice"],b["units"]["twice"])
            if arm=="viewduty":
                self.assertEqual(b["units"]["largest"].replace("    xs = part_1(xs)\n",""),a["units"]["largest"])
                self.assertNotIn("part_1",b["units"]["twice"])

    def test_cannot_observe_or_cannot_separate(self):
        d,_ = self.produce("baseretunea",["    return [1]",*START[1:],LOCAL],order())
        a = d["attempts"][0]
        self.assertTrue(shape.lost_distinction(order(),a))
        for result in ("unobserved","largest args=[[1, 2]] expected=[2] raised=ValueError",
                       "largest args=[[1, 2]] expected=[2] actual=[10]"):
            x = deepcopy(a)
            x["trace"]["conditions"][1]["result"] = result
            self.assertIsNone(shape.lost_distinction(order(),x))
        x = deepcopy(a)
        x["trace"]["calls"]["twice"]["uses"] = ["largest"]
        self.assertIsNone(shape.lost_distinction(order(),x))

    def test_decline_and_retain(self):
        for reply in ("    return xs","    import os\n    return xs","    return [3]"):
            d,r = self.produce("baseviewdutya",["    return [1]",*START[1:],reply,LOCAL],order())
            self.assertEqual(r["status"],"Review")
            self.assertEqual(len(events(d,"distinction")),1)
            self.assertEqual(d["attempts"][-1]["base"],1)
            self.assertEqual(r["calls"],5)
