import unittest

import test_e107 as lab
from test_construct import events
from test_shape207 import draft
from cpe.studio import retention, lab_worker


BODY = """def readings(xs):
    v = 5
    out = []
    for x in xs:
        out.append(v)
        v += x
    return out
"""
GOOD = BODY.replace("v += x","v = min(5, v+x)")


def order(extra=()):
    tests = [([2,-1,-2],[5,5,4]),([-2,1],[5,3]),([-1,-2],[5,4]),*extra]
    return dict(kind="library",linkage="dag/1",request="Report readings before updates.",
        files={"limits.md":"Start at five. Add each integer and cap at five."},
        api=[dict(name="readings",purpose="Prior readings",tests=[
            dict(args=[xs],expected=ys) for xs,ys in tests])])


class Retention(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_upper_bound_and_intervention_removed(self):
        data,r = self.produce("basefalsifya",[BODY],order([([3],[5])]))
        self.assertEqual((r["status"],r["calls"]),("Review",1))
        event, = events(data,"persistence")
        self.assertEqual((event["guard"],event["delay"],event["prefix"]["shared"]),(">",1,[5]))
        self.assertEqual(event["challenge"]["xs"],[3,-1])
        self.assertTrue(events(data,"retest")[0]["kept"])
        self.assertNotIn("cpe_path",data["current"])
        self.assertNotIn("len(",data["current"])
        self.assertIn("if v > 5: v = 5",data["current"])
        self.assertEqual(r["tools"],len(event["measurements"])+3)

    def test_public_pass_skips(self):
        data,r = self.produce("basefalsifyb",[GOOD],order())
        self.assertEqual((r["calls"],r["tools"]),(1,2))
        self.assertFalse(events(data,"persistence"))

    def test_do_not_generalize_when_correct_case_would_break(self):
        spec = order([([1,-1],[5,6])])
        d = draft(BODY,spec)
        job = retention.opportunity(spec,d,"readings")
        row,body = retention.experiment(job,d,"readings",lab_worker.run,behavior=True)
        self.assertIsNone(body)
        self.assertEqual(row["outcome"],"control lost")

    def test_unreliable_probe_does_not_mean_a_bad_update(self):
        spec = order()
        d = draft(BODY,spec)
        job = retention.opportunity(spec,d,"readings")
        for answer in (dict(ok=False),dict(ok=True,value=[[5,7,6],[True,6,4]]),
                        dict(ok=True,value=[[5,5,4],[7,6,4]])):
            row,body = retention.experiment(job,d,"readings",lambda *args:answer,behavior=True)
            self.assertIsNone(body)
            self.assertEqual(row["outcome"],"unavailable")

    def test_no_assumption_on_observation_time(self):
        self.assertFalse(list(retention.sites(BODY.replace("v += x","continue"))))
        self.assertFalse(list(retention.sites(BODY.replace("v += x","v = x").replace("append(v)","append(x)"))))
        self.assertFalse(list(retention.sites(BODY.replace("v = 5","cpe_path = 5"))))
        spec = order()
        spec["api"][0]["tests"][0]["expected"][0]=6
        self.assertIsNone(retention.opportunity(spec,draft(BODY,spec),"readings"))

    def test_reject_when_other_failure_remains(self):
        spec = order([([-1,0,0,0],[5,3,3,3])])
        d,r = self.produce("basefalsifyb",[BODY,GOOD,GOOD,GOOD,GOOD],spec)
        self.assertFalse(events(d,"retest")[0]["kept"])
        self.assertEqual(d["attempts"][1]["selected"],1)
        self.assertEqual(len(events(d,"persistence")),1)
        self.assertIn("separately reset",self.messages[1])
        self.assertNotIn("separately reset",self.messages[2])
