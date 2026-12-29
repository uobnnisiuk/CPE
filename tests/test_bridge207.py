import json
import unittest

from cpe.studio import bridge, projection, workshop
from test_shape207 import draft


XS = ([2,-3,2,0],[1,1,-2,3],[])
ORDER = dict(kind="library",linkage="dag/1",request="Report totals and positive total positions.",
             files={"spec.md":"Positions are one based."},
             api=[dict(name=name,purpose=name,tests=[dict(args=[x],expected=y)
                         for x,y in zip(XS,outputs,strict=True)])
                  for name,outputs in (("totals",[[2,-1,1,1],[1,2,0,3],[]]),
                                       ("positions",[[1,3,4],[1,2,4],[]]))])
BASE = ("def totals(xs): return [sum(xs[:j+1]) for j in range(len(xs))]\n"
        "def positions(xs): return []\n")


class Projection(unittest.TestCase):
    def test_synthesize_consumer_only(self):
        original = draft(BASE,ORDER)
        job = bridge.opportunity(ORDER,original)
        edit = projection.match(job)
        self.assertEqual(edit["width"],1)
        body = projection.render(edit)
        final = draft(workshop.combine(original,job["target"],body),ORDER)
        self.assertEqual(final["screen"]["verdict"],"Pass")
        self.assertEqual(final["units"]["totals"],original["units"]["totals"])
        self.assertEqual(final["trace"]["calls"]["positions"]["uses"],["totals"])
        self.assertIsNone(bridge.opportunity(ORDER,final))

    def test_unavailable_provider_and_cycles(self):
        for source in (BASE.replace("return [sum(xs[:j+1]) for j in range(len(xs))]","return []"),
                       BASE.replace("return [sum","positions(xs); return [sum")):
            self.assertIsNone(bridge.opportunity(ORDER,draft(source,ORDER)))

    def test_expression_contract(self):
        for expr in ("1)\n    return [1]",1,"#","", "9"*641):
            self.assertIsNone(bridge.assemble({},json.dumps({"emit":expr})))

    def test_no_fit(self):
        job = bridge.opportunity(ORDER,draft(BASE,ORDER))
        job["examples"][0]["needed"] = [400]
        self.assertIsNone(projection.match(job))

    def test_prefix_lifetime(self):
        edit = dict(target="positions",provider="totals",
                    emit="now if i > 0 and (now > peak or now < floor) else None")
        contract = dict(ORDER,api=[ORDER["api"][0],dict(ORDER["api"][1],tests=[
            dict(args=[x],expected=y) for x,y in zip(XS,([-1],[2,0,3],[]),strict=True)])])
        product = workshop.combine(draft(BASE,ORDER),"positions",projection.render(edit))
        self.assertEqual(draft(product,contract)["screen"]["verdict"],"Pass")
