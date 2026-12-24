import unittest
from cpe.plant import version
from cpe.studio import rehearsal, witnesses


class Witnesses(unittest.TestCase):
    sample = """def trial(xs):
    omitted = []
    for t in range(1, 13):
        ok = False
        for i in range(5):
            for j in range(5):
                if i*3+j*5 == t:
                    ok = True
                    break
        if not ok:
            omitted.append(t)
    return omitted
"""

    def test_real_trace(self):
        obs = dict(source=version(self.sample),result=[1,2,4,7])
        data = witnesses.recover(self.sample,obs,[3,5,6,7,8,13],rehearsal.vary)
        self.assertTrue(data["usable"])
        self.assertEqual(data["fields"], ["i","j"])
        self.assertEqual(data["observation"]["points"], [3,5,6,7,8])
        self.assertIn("8=3+5", witnesses.display(data,obs))
        obs["result"] = [1,2,4]
        self.assertFalse(witnesses.recover(self.sample,obs,[3,7],rehearsal.vary)["usable"])

    def test_no_unbounded_instrumentation(self):
        for text in ("def",self.sample.replace("1, 13","1, 2000000"),
                     self.sample.replace("range(5)", "xs"),
                     self.sample.replace("if not ok","if ok"),
                     self.sample.replace("return omitted","return 27")):
            self.assertIsNone(witnesses.instrument(text))

    def test_refuse_unjustified_addition(self):
        for rows in ([], [(3,[1,0]),(6,[2,0])], [(3,[1]),(4,[2])],
                     [(1,[1]),(3,[1])],[(1,[1]),(4,[0.5])],[(1,[1])]):
            self.assertEqual(witnesses.additive(rows),"")
