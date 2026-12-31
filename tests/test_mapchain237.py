"""Conservative decisions at the public specification boundary."""
import unittest

from cpe.studio import mapchain as m


class Maps(unittest.TestCase):
    def test_different_hypotheses_can_survive_a_holdout(self):
        terms = {("//",2,False):{},("ceil",2,False):{}}
        def study(inputs):
            rows = [dict(x=[x],y=[x//2]) for x in inputs]
            return m.explain(rows,"x","y",terms)
        self.assertEqual(study([2,4,6])["state"],"ambiguous")
        self.assertEqual(study([2,4,7])["omissions"],[1,2])
        self.assertEqual(study([2,4,6,7])["expression"],"(value // 2)")
        self.assertEqual(study([2,4,5])["state"],"low variation")
        self.assertEqual(m.explain([dict(x=[1,2,3,1],y=[1,2,3,4])],"x","y",terms)["state"],
                         "conflict")

    def test_ambiguity_in_several_splits_prevents_proposal(self):
        terms = {("*",2,False):{},("+",1,False):{},("+",2,False):{}}
        rows = [dict(x=[1],y=[2]),dict(x=[2],y=[4]),dict(x=[3],y=[6])]
        self.assertEqual(m.explain(rows,"x","y",terms)["state"],"supported")
        # Distinct alternatives explain two of the three splits.
        rows = [dict(x=[i],y=[i//3]) for i in [1,3,8]]
        alternatives = {("//",3,False):{},("ceil",4,False):{},("//",4,False):{}}
        self.assertEqual(m.explain(rows,"x","y",alternatives)["state"],"unstable")

    def test_integer_domain(self):
        for a in (-5,0,5):
            for b in (-2,2):
                v = m.apply(("ceil","input",False),b,a)
                self.assertEqual(v,-((-a)//b))
        self.assertIsNone(m.apply(("//","input",True),3,0))
        self.assertIsNone(m.apply(("*",100,False),0,10**8))

    def test_no_hidden_operands_or_evaluation(self):
        order = dict(request="Maximum 10 slots.",files={},api=[dict(purpose="Qty",tests=[99])])
        def extract(code):
            return m.evidence(order,[dict(number=2,text=code)])
        self.assertFalse(extract("def samples("))
        self.assertFalse(extract("def samples(xs): return '3 + x'"))
        terms = extract("def samples(xs): return missing(xs) - another")
        self.assertEqual({k[1] for k in terms},{"input",10})
        self.assertEqual(terms["-",10,True]["changes"],["order literal"])
        self.assertIsNone(extract("def samples(x): return ["+",".join(
            f"x//{i}" for i in range(1,18))+"]"))
