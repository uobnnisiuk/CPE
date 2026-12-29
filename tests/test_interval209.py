import unittest

import test_e107 as lab
from cpe.studio import bridge, intervals, projection, runtime, workshop
from test_shape207 import draft
from test_construct import events

XS = ([3,2,0,0,4],[0,1,7,0,2,8],[2,3,6],[],[0,0])
PROVIDER = "def readings(xs): return [x*2 for x in xs]\n"
BASE = PROVIDER+"def report(xs): return []"


def order(goals):
    return dict(kind="library",linkage="dag/1",request="Report doubled measurements and intervals.",
        files={"rules.md":"Use separate adjacent stretches of positive readings."},
        api=[dict(name=name,purpose=name,tests=[dict(args=[x],expected=y) for x,y in zip(XS,ys,strict=True)])
             for name,ys in (("readings",[[v*2 for v in x] for x in XS]),("report",goals))])


class Runs(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_summaries_and_reset(self):
        for edge,ys in (("first",[[1,5],[2,5],[1],[],[]]),("last",[[2,5],[3,6],[3],[],[]]),
                        ("count",[[2,1],[2,2],[3],[],[]]),("sum",[[10,8],[16,20],[22],[],[]])):
            spec = order(ys)
            initial = draft(BASE,spec)
            job = bridge.opportunity(spec,initial)
            edit = intervals.match(job)
            self.assertEqual(edit["bounds"],edge)
            body = intervals.render(edit)
            final = draft(workshop.combine(initial,"report",body),spec)
            self.assertEqual(final["screen"]["verdict"],"Pass")
            self.assertEqual(final["units"]["readings"],PROVIDER)

    def test_ambiguous_reduction_and_no_evidence(self):
        for ys in ([[1,4],[2,4],[1],[],[]],[[],[],[],[],[]]):
            spec = order(ys)
            job = bridge.opportunity(spec,draft(BASE,spec))
            self.assertTrue(not job or not intervals.match(job))

    def test_exhaust_ordinary_first(self):
        spec = order([[10,8],[16,20],[22],[],[]])
        self.assertIsNone(projection.match(bridge.opportunity(spec,draft(BASE,spec))))
        d,r = self.produce("basespana",[BASE]*5,spec)
        self.assertEqual((r["status"],r["calls"]),("Review",5))
        plan, = events(d,"salvage")
        self.assertEqual(plan["edit"]["kind"],"interval")
        self.assertEqual(runtime.allocation("basespana"),runtime.allocation("baseunita"))
