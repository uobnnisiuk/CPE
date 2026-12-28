import unittest

import test_e107 as lab
from test_construct import events
from cpe.studio import fitting


class Fit(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_cheap_and_blocked(self):
        for text in (lab.GOOD,lab.GOOD+"\ndef part_1(xs): return 0"):
            data,r = self.produce("basefita",[text])
            self.assertEqual((r["status"],r["calls"]),("Review",1))
            self.assertEqual(data["current"],lab.GOOD+"\n")
            self.assertEqual(len(events(data,"trimming")),int(text!=lab.GOOD))
            self.assertFalse(events(data,"preparation-test"))

    def test_retest_and_route(self):
        for method,count in (("state",2),("branches",1),("none",0)):
            data,r = self.produce("basefitb",[lab.BAD+"\ndef part_1(xs): return 0",
                    '{"gap":"uncertain","method":"'+method+'"}',"    return 2*size(xs)"])
            self.assertEqual((r["status"],r["calls"]),("Review",3))
            report, = events(data,"preparation-test")
            self.assertEqual(len(report["observations"]),count)
            self.assertEqual(report["method"],method)
            self.assertEqual("Measurements" in self.messages[2],bool(count))

    def test_prefix_bound(self):
        xs = list(range(30))
        task = ("f",[dict(args=[xs])],[])
        self.assertEqual([len(x) for x in fitting.samples({},None,task,"state")],[1,16,29,30])
        self.assertEqual(fitting.samples({},None,("f",[dict(args=[[]])],[]),"state"),[[]])
