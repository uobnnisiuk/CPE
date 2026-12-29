import unittest
import test_e107 as lab
from test_block210 import BASE, order, XS
from test_construct import events
from test_shape207 import draft
from cpe.studio import composition, runtime


def job():
    return order([[2*x for x in xs] for xs in XS])


class Composition(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_stable_and_mandatory_screen(self):
        spec = job()
        data,r = self.produce("basecomposea",[BASE],spec)
        self.assertEqual((r["calls"],r["status"]),(1,"Review"))
        self.assertFalse(events(data,"handoff"))
        edit = events(data,"automatic")[0]["edit"]
        self.assertEqual(edit["omissions"],[1,2,3])
        a,b = data["attempts"]
        self.assertEqual(a["sources"]["levels"],b["sources"]["levels"])
        self.assertEqual(b["trace"]["calls"]["sums"]["uses"],["levels"])
        self.assertEqual(b["screen"]["verdict"],"Pass")
        clean,r = self.produce("basecomposeb",[data["current"]],spec)
        self.assertEqual(r["calls"],1)
        self.assertFalse(events(clean,"automatic"))
        self.assertEqual(runtime.allocation("basecomposea"),runtime.allocation("baseunita"))

    def test_upstream_can_precede_earlier_output(self):
        spec = job()
        spec["api"][0].update(name="values",purpose="values")
        spec["api"].reverse()
        raw = BASE.replace("x*2","x*3").replace("levels","values")
        data,r = self.produce("basecomposea",[raw,"    return [x*2 for x in xs]"],spec)
        step, = events(data,"dependency-order")
        self.assertEqual((step["provider"],step["target"]),("values","sums"))
        self.assertEqual((r["calls"],r["status"]),(2,"Review"))

    def test_do_not_guess_from_duplicates_or_raw(self):
        spec = job()
        for a in spec["api"]:
            a["tests"][1] = a["tests"][0]
        self.assertIsNone(composition.confirmed(spec,draft(BASE,spec),"sums"))
        raw = BASE.replace("x*2","x")
        spec = order(XS)
        for t in spec["api"][0]["tests"]:
            t["expected"] = t["args"][0]
        self.assertIsNone(composition.confirmed(spec,draft(raw,spec),"sums"))
        d,r = self.produce("basecomposeb",[raw,'{"choice":"A"}'],spec)
        self.assertTrue(events(d,"handoff"))
        self.assertFalse(events(d,"automatic"))

    def test_keep_local_when_operator_missing(self):
        spec = order([[x+2 for x in xs] for xs in XS])
        data,r = self.produce("basecomposea",[BASE,"    return [sum(x+2 for x in xs[i:i+2]) for i in range(0,len(xs),2)]"],spec)
        self.assertEqual(r["status"],"Review")
        self.assertFalse(events(data,"handoff"))
        self.assertNotIn("Current module (data)",self.messages[1])

    def test_ambiguous_raw_is_not_evidence_of_absence(self):
        rows = [("111000111010",[3,3,1]),("1101110110000110",[2,3,2,2]),
                ("10011100111000010100",[1,3,3,1,1])]
        raw = dict(provider="values",target="sums",examples=[
            dict(xs=list(map(int,x)),history=list(map(int,x)),needed=y) for x,y in rows])
        self.assertEqual(composition.matches(raw),[])
        self.assertIsNone(composition.matches(raw,cross_check=True))
