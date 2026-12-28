import unittest
from unittest.mock import patch
from cpe.plant import Halt
from cross_demand194 import CATALOG, decision, instruction, selector
from inspect_cli194 import assess, extract, study


class Needs(unittest.TestCase):
    def test_only_registered_advice(self):
        problem = dict(action="select",rows=[[3],[5]])
        ordinary = instruction({},problem,"sample",None)
        for name,card in CATALOG.items():
            self.assertNotIn(card["advice"],selector({},problem)["text"])
            self.assertEqual(instruction({},problem,"sample",name),dict(
                ordinary,text=card["advice"]+"\n"+ordinary["text"]))
        with patch.dict(CATALOG,{"injected":{}}):
            with self.assertRaises(Halt):
                selector({},problem)
            with self.assertRaises(Halt):
                instruction({},problem,"sample","branches")

    def test_decision(self):
        p = dict(action="select",rows=[[3],[5]])
        self.assertEqual(decision(p,'{"row":1,"reason":"ok"}'), [5])
        for v in ("-1","true","2"):
            self.assertIsNone(decision(p,'{"row":'+v+',"reason":"bad"}'))
        p = dict(action="review",flags=["x","kept"])
        self.assertEqual(decision(p,'{"x":true,"kept":false,"reason":"x"}'), ["x"])
        for v in ("1","false"):
            self.assertIsNone(decision(p,'{"x":'+v+',"kept":false,"reason":"x"}'))

    def test_readiness(self):
        self.assertIsNone(extract("pcb","diagnostic about drc"))
        self.assertIsNone(extract("sch","Usage: pcb [-h] {erc}"))
        self.assertIsNone(extract("sch","Usage: sch [-h] {erc,erc}"))
        self.assertIsNone(extract("version","9.2.0 beta"))
        self.assertEqual(extract("version","7.0.11\n"),"7.0.11")
        facts = {"pcb":extract("pcb","Usage: pcb [-h] {export,drc}"),"sch":None,
                 "version":"9.0.0","pcb export":["step"],"sch export":["netlist"]}
        self.assertEqual(assess(facts)["automated_checks"],{"sch erc":"unknown","pcb drc":"listed"})
        self.assertEqual(assess(facts)["assembly_exchange"],
                         {"sch export netlist":"unknown","pcb export pos":"absent","pcb export step":"listed"})
        receipt = study(lambda:facts)
        self.assertIs(receipt["qualified"],False)
        self.assertEqual(receipt,study(lambda:facts))
        facts["pcb"] = []
        self.assertNotEqual(receipt["evidence"],study(lambda:facts)["evidence"])
