import unittest

from cpe.studio import counterexample as ce, finite, lab_worker


def point(code,xs):
    return lab_worker.run({"probe.py":code},"probe",xs)


class Counterexamples(unittest.TestCase):
    def compare(self,expr,prior="xs[0] < 4"):
        return ce.investigate("def rules(xs):\n    return "+expr,
            {"probe.py":"def probe(xs):\n    return "+prior},[[1,2,3,4]],[1],finite.sweep,point)

    def test_two_directions(self):
        r = self.compare("{'even':xs[0]%2==0,'min':xs[0]>0}")
        self.assertEqual(r["pairs"]["one"],dict(xs=[1],failed=["even"],kept=True))
        self.assertEqual(r["pairs"]["excluded"],dict(xs=[4],failed=[],kept=False))
        self.assertEqual(r["selected"],[2])

    def test_keep_without_an_isolated_failure(self):
        for expr in ("{'x':xs[0]>2,'y':xs[0]>1}", "{'x':True}", "{'x':False}",
                     "{'kept':True}", "{'x':1}", "{}","open('x')"):
            self.assertEqual(self.compare(expr)["selected"],[1])

    def test_empty_scope(self):
        def unused(*args):
            self.fail("invalid domain executed")
        self.assertEqual(ce.investigate("",{},[],[1],unused,unused)["pairs"],{})
