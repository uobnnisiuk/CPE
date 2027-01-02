import unittest
from copy import deepcopy

import test_e107 as lab
from test_construct import events
from test_duties250 import SIZE, TWICE, WRONG
from cpe.studio import construct, runtime

SHADOW = "    twice = len(xs)\n    return twice"
OLD = [SHADOW,WRONG,WRONG]


class Workpiece(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_link_from_recovery_without_selecting_it(self):
        for mode,old,initial in (("anchor","retune",OLD),("earlyanchor","viable",OLD[:2])):
            arm = "base"+mode+"a"
            self.assertEqual(runtime.allocation(arm),runtime.allocation("base"+old+"a"))
            g,s = self.produce(arm,initial+["    return 2*size(xs)"])
            self.assertEqual(s["status"],"Review")
            self.assertEqual(len(events(g,"duty-result")),len(initial))
            self.assertEqual(events(g,"workpiece"),[dict(active=1,source=2,
                target="twice",preserve=["size"],slot=len(initial)+1)])
            a,b,c = g["attempts"]
            self.assertFalse(a["units"])
            self.assertEqual((a["selected"],b["selected"],c["selected"]),(1,1,3))
            self.assertEqual((c["base"],c["material"]),(1,2))
            self.assertEqual(b["sources"]["size"],c["sources"]["size"])
            self.assertEqual(c["screen"]["checked"],2)
            self.assertEqual(c["actual"]["changed"],["twice"])
            self.assertEqual(c["added"],[1,2])
            self.assertEqual(c["plan"]["target"],"twice")

    def test_failure_preserves_product_and_next_whole_opportunity(self):
        for failure in (WRONG,"    return missing(xs)", TWICE+"\ndef size(xs): return 2"):
            g,r = self.produce("baseanchorb",OLD+[failure,lab.GOOD])
            self.assertEqual(len(events(g,"workpiece")),1)
            self.assertEqual(r["calls"],5)
            self.assertEqual(g["attempts"][2]["selected"],1)
            self.assertEqual(g["attempts"][-1]["base"],1)
            self.assertEqual(g["attempts"][-1]["plan"]["target"],"all")
            self.assertEqual(r["status"],"Review")

    def test_do_not_displace_an_available_solution_or_ordinary_repair(self):
        for initial in ([SIZE,TWICE],[SHADOW,TWICE],[SIZE,WRONG,WRONG,TWICE],OLD):
            mode = "baseretunea" if initial==OLD else "baseanchora"
            g,r = self.produce(mode,list(initial)+[lab.GOOD])
            self.assertFalse(events(g,"workpiece"))
            self.assertEqual(r["status"],"Review")

    def test_no_unobserved_or_dependent_sibling(self):
        g,_ = self.produce("baseanchora",OLD+[TWICE])
        first,recovered = g["attempts"][:2]
        def allowed(d):
            return construct.recovered_task(lab.ORDER,first,[first,d])
        self.assertIsNotNone(allowed(recovered))
        for result in ("unobserved","failed"):
            d = deepcopy(recovered)
            d["trace"]["conditions"][0]["result"] = result
            self.assertIsNone(allowed(d))
        d = deepcopy(recovered)
        d["trace"]["calls"]["size"]["uses"] = ["twice"]
        self.assertIsNone(allowed(d))
        d = deepcopy(recovered)
        d["selected"] = 2
        self.assertIsNone(allowed(d))
