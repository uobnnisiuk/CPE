"""Synthetic controls. No model results, acceptance tests or private fixtures."""
from types import SimpleNamespace
import unittest

from cpe.plant import encode, version
from cpe.studio import grounds, links, semantic
from cpe.studio.lineage import Lineage
from cpe.studio.session import Workspace


class AddressTests(unittest.TestCase):
    def setUp(self):
        self.order = dict(kind="writing",request="Outline",
                          files={"a.md":"Winter only.", "b.md":"Also 2.5% unless approved."})
        self.units = ["Summer. [a.md]\n","B. [b.md]\n"]
        self.refs = links.bindings(self.order,None)
        self.assess = dict(u1=dict(source="a.md",relation="contradicted",reason="Wrong season"),
                           u2=dict(source="b.md",relation="uncertain",reason="Check details"))

    def test_no_decimal_truncation(self):
        hit = grounds.search(self.order,"unless")["hits"][0]
        self.assertEqual(hit["quote"],self.order["files"]["b.md"])
        self.assertEqual(grounds.search({"files":{"b.md":"Hello "*100+"."}},"Hello")["hits"],[])

    def test_source_selection_bounded(self):
        for reply in ["", "{}", encode(dict(self.assess,u1=dict(self.assess["u1"],source="hidden"))).decode()]:
            self.assertIsNone(links.inspect(self.units,self.refs,"",lambda *_:reply))
        self.assertIsNone(links.inspect(self.units*5,self.refs,"",lambda *_:self.fail("over bound")))
        self.assertEqual(links.choose(self.assess),"u1")
        self.assess["u1"]["relation"]="missing"
        self.assess["u2"]["relation"]="contradicted"
        self.assertEqual(links.choose(self.assess),"u2")
        self.assess["u1"]["relation"]=self.assess["u2"]["relation"]="uncertain"
        self.assertIsNone(links.choose(self.assess))

    def test_editor_cannot_change_untargeted_lines(self):
        for replacement in ["Winter. [b.md]","3 winters. [a.md]","Winter. [a.md]\nB. [b.md]",""]:
            self.assertIsNone(links.propose("u1",self.assess,self.refs,self.units,True,
                lambda *_:encode(dict(action="revise",revision=replacement)).decode()))
        sheet = "k,n\nA,1\nB,5\n"
        source = links.bindings(self.order,sheet)["row2"]
        self.assertFalse(links.constrained("old","New 5. New 5.","row2",source,False))
        self.assertFalse(links.constrained("old","New 1.","row2",source,False))
        self.assertTrue(links.constrained("old","New 5.","row2",source,False))

    def test_expiry_including_cross_checks(self):
        ws = Workspace()
        old = "".join(self.units)
        passed = dict(verdict="Pass")
        ws.save(old,passed)
        cell = SimpleNamespace(mode="bridge",inference_limits=dict(calls=5,tools=5,output=2000,tokens=9999),
                               totals=dict(calls=0,tools=0,output_tokens=0,input_tokens=0,
                                           plan_calls=0,repairs=0),
                               plan_ceiling=4, log=SimpleNamespace(send=lambda *a,**kw:None),
                               tool=lambda role,spec,*args:grounds.search(*args))
        m = dict(current=old,first=old,workspace=ws.__dict__,terminal="checked", diagnostic=passed)
        proposals = iter([self.assess, dict(action="revise",revision="Winter. [a.md]")])
        material = semantic.revisit(cell,self.order,m,lambda *_:encode(next(proposals)).decode(),
                                    lambda op,role,fn,context:fn(),lambda text:passed)
        self.assertEqual(material["current"],old.replace("Summer","Winter"))
        g = Lineage(**material["reasoning"]["graph"])
        g.check()
        affected = set(g.withdrawals[0]["affected"])
        for key,row in g.nodes.items():
            if row["kind"] in ("claim","observation","interpretation"):
                self.assertIn(key,affected)
            elif row["kind"] in ("attachment","basis","edit"):
                g.get(key)
        g.withdraw(next(k for k,r in g.nodes.items() if r["kind"]=="attachment"),"source withdrawn")
        g.check()
        self.assertIn(material["reasoning"]["successor"],g.withdrawals[-1]["affected"])
