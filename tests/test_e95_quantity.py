"""Values are supplied only by prototype/1 in this exercise."""
import json
from types import SimpleNamespace
import unittest

from cpe.plant import Halt, version
from cpe.studio import amend, prototypes, quantity, reasoning
from cpe.studio.lineage import Lineage


class MeasurementIdentity(unittest.TestCase):
    def setUp(self):
        self.order = dict(kind="argument",request="Answer these.",files={"a.md":"Given an input."})
        self.target = dict(quantity="magnitude",unit="points")
        self.formulas = dict(steps=[dict(name=k,expression=v) for k,v in
                                  (("a","29"),("b","a + 4"),("other","b * 2"),("last","other"))])
        self.program = amend.formula(json.dumps(self.formulas))
        self.report = prototypes.experiment(self.order,self.program)

    def test_binding(self):
        for field in ("-","a","last","unknown"):
            self.assertIsNone(quantity.identify(self.order,self.target,self.program,self.report,
                lambda *args:json.dumps(dict(why="Tentative",field=field))))
        with self.assertRaises(Halt):
            quantity.identify(self.order,self.target,self.program,dict(self.report,contract="fake"),None)
        with self.assertRaises(Halt):
            quantity.identify(self.order,self.target,self.program,dict(self.report,artifact="fake"),None)
        chosen = quantity.identify(self.order,self.target,self.program,self.report,
            lambda *args:json.dumps(dict(why="Tentative",field="b")))
        self.assertEqual([x["name"] for x in chosen["trace"]],["a","b"])
        self.assertEqual(quantity.compare(chosen,dict(self.target,prediction=33)),"agreement")
        with self.assertRaises(Halt):
            quantity.compare(chosen,dict(self.target,prediction=33,unit="count"))

    def test_reconstruction(self):
        g = Lineage()
        root = g.put("order",version(self.order),scope="fixed")
        cell = SimpleNamespace(mode="align",tool=lambda r,n,o,p:prototypes.experiment(o,p))
        def infer(node,role,msg,limit):
            if node=="questions":
                return json.dumps(dict(jobs=["First?","Second?","Separate?"]))
            if node=="estimate":
                return json.dumps(dict(self.target,rule="old assumption",prediction=40,applies=["q1","q2"]))
            if node=="reason":
                return "Independent." if "Separate?" in msg["text"] else "Old dependent statement."
            if node=="derive":
                return json.dumps(self.formulas)
            if node=="identify":
                for v in ("40","33","66","old assumption"):
                    self.assertNotIn(v,msg["text"])
                return json.dumps(dict(why="A sum.",field="b"))
            self.assertIn("33",msg["text"])
            self.assertNotIn("other",msg["text"])
            self.assertNotIn("Old dependent",msg["text"])
            if node=="rethink":
                return "Updated."
            self.assertEqual(node,"synthesize")
            self.assertIn("Independent.",msg["text"])
            self.assertEqual(msg["text"].count("Updated."),2)
            return "New product."
        body,_,record = reasoning.develop(cell,self.order,[{}],None,g,root,infer,
                                          lambda action,r,f,v:f())
        self.assertEqual(body,"New product.\n")
        plan = record["finding"]
        self.assertEqual(plan["status"],"disagreement")
        self.assertEqual(record["slots"]["q3"],plan["original"]["q3"])
        g.check()
        for k in ("q1","q2"):
            with self.assertRaises(Halt):
                g.get(plan["original"][k])
        g.withdraw(plan["measurement"],"changed reading")
        g.get(record["slots"]["q3"])
        with self.assertRaises(Halt):
            g.get(record["assembly"])
