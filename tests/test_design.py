import json
import unittest

from cpe.plant import Halt
from cpe.studio import instruments, inspection
from exam_studio import evaluate
import test_e107 as lab
from test_construct import events


ORDER = dict(kind="design",request="Specify an integer configuration.",
             files={"notes.md":"a is four. b equals a."},fields=["a","b"])
RIGHT = '{"a":4,"b":4}'
WRONG = '{"a":3,"b":4}'
CLAUSES = "(= a 4))\n(assert (= b a))"


class Plan(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_install_from_infeasible(self):
        data,r = self.produce("synthesize",[WRONG,CLAUSES],ORDER)
        self.assertEqual(r["status"],"Review")
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))
        self.assertEqual(events(data,"binding")[0]["result"]["status"],"unsat")
        self.assertTrue(events(data,"installation")[0]["changed"])
        self.assertNotIn(WRONG,self.messages[1])

    def test_no_rewrite_from_alternative(self):
        data,r = self.produce("synthesize",[RIGHT,"(= a b))"],ORDER)
        self.assertEqual(len(data["attempts"]),1)
        self.assertFalse(events(data,"formulation")[0]["result"]["unique"])

    def test_free_agent_can_install(self):
        data,r = self.produce("atelier",[WRONG,lab.command("smt"),CLAUSES,
                          lab.command("adopt"),lab.command("finish")],ORDER)
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))

    def test_retry(self):
        data,r = self.produce("synthesize",[WRONG,"true",CLAUSES],ORDER)
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))

    def test_checks(self):
        self.assertEqual(instruments.validate(ORDER),ORDER)
        with self.assertRaises(Halt):
            instruments.validate(dict(ORDER,fields=["a","a"]))
        good = [json.loads(RIGHT)]
        for raw in ['{"a":true,"b":4}', '[["a",4],["b",4]]', '{"a":4,"a":4,"b":4}',
                    RIGHT+".", '{"a":4,"b":4.0}', '{"a":4,"b":4,"c":4}',"{}"]:
            self.assertEqual(instruments.incident(ORDER,raw)["verdict"],"Fail")
            self.assertEqual(inspection.inspect(ORDER,raw)["verdict"],"Fail")
            self.assertEqual(evaluate(ORDER,raw,good)["verdict"],"Fail")
        self.assertEqual(evaluate(ORDER,WRONG,good)["verdict"],"Fail")
        self.assertEqual(evaluate(ORDER,RIGHT,good)["verdict"],"Pass")
        self.assertEqual(evaluate(ORDER,RIGHT)["verdict"],"Inconclusive")

    def test_inadequate_translation_is_not_acceptance(self):
        data,r = self.produce("synthesize",[WRONG,"(= a 3))\n(assert (= b 4))"],ORDER)
        self.assertEqual(r["status"],"Review")
        self.assertEqual(events(data,"binding")[0]["result"]["status"],"sat")
        self.assertEqual(evaluate(ORDER,data["current"],[json.loads(RIGHT)])["verdict"],"Fail")

    def test_translate_unknowns_and_install(self):
        notes = json.dumps(dict(route="solve",meaning="two integer counts",relations="both four"))
        for mode,seq in (("translate",[notes,CLAUSES[1:]]),
                         ("atelier",[lab.command("formalize"),notes,CLAUSES[1:],
                                     lab.command("adopt"),lab.command("finish")])):
            data,r = self.produce(mode,[WRONG,*seq],ORDER)
            self.assertEqual(r["status"],"Review")
            self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))
            self.assertEqual(events(data,"interpretation")[0]["notes"],json.loads(notes))

    def test_translate_no_equipment_for_given_values(self):
        notes = json.dumps(dict(route="given",meaning="counts",relations="given"))
        data,r = self.produce("translate",[RIGHT,notes],ORDER)
        self.assertEqual(r["calls"],2)
        self.assertFalse(events(data,"formulation"))

    def test_design_source_scope(self):
        order = dict(ORDER,request="x"*3999,files={"s.md":"a"})
        self.assertEqual(instruments.validate(order),order)
        for edit in [dict(request="x"*4000),dict(request="<|"),dict(files={"bad":"x"})]:
            with self.assertRaises(Halt):
                instruments.validate(dict(order,**edit))
        with self.assertRaises(Halt):
            instruments.validate(dict(kind="argument",request=order["request"],files=order["files"]))
