from dataclasses import replace
import json
import unittest
from unittest.mock import patch
from cpe.studio import smt, design, refine
from test_design import ORDER, RIGHT, WRONG, CLAUSES
from test_construct import events
import test_e107 as lab


NOTES = json.dumps(dict(route="solve",meaning="counts",relations="both four"))
EXACT = CLAUSES[1:]
LOOSE = "= b 4))"
EXTRA = "= a 3))\n(assert (= b 4))"


def decide(choice, **predictions):
    return json.dumps(dict(choice=choice,reason="read the scope",relations="a=4,b=a",**predictions))


class Refinement(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_direct(self):
        data,r = self.produce("refine",[RIGHT,NOTES.replace("solve","given")],ORDER)
        self.assertEqual(r["calls"],2)
        self.assertFalse(events(data,"formulation"))

    def test_missing_clause(self):
        data,r = self.produce("refine",[WRONG,NOTES,LOOSE,EXACT,
            decide("revise",Aonly="unsat"),EXACT],ORDER)
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))
        self.assertEqual(r["status"],"Review")
        self.assertNotIn("both four", self.messages[3])
        rows = [e["row"] for e in events(data,"difference")]
        example, = [q["example"] for q in rows if q["status"]=="sat"]
        self.assertNotEqual(example["a"],4)
        retest, = events(data,"revisit")
        self.assertEqual(retest["example"],example)
        self.assertEqual(retest["result"]["status"],"unsat")

    def test_overconstraint_keep_incumbent(self):
        data,r = self.produce("refine",[RIGHT,NOTES,EXTRA,EXACT,
            decide("B",Aonly="unsat",Bonly="sat")],ORDER)
        self.assertEqual(r["status"],"Review")
        self.assertEqual(len(data["attempts"]),1)
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))

    def test_prediction_and_repair_disagree(self):
        data,r = self.produce("refine",[WRONG,NOTES,EXTRA,EXACT,
            decide("revise",Aonly="unsat",Bonly="sat"), EXTRA,EXACT],ORDER)
        self.assertIn("conflicts",self.messages[-1])
        self.assertEqual(len(events(data,"revisit")),4)
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))

    def test_agreement_can_be_wrong(self):
        data,r = self.produce("refine",[RIGHT,NOTES,EXTRA,EXTRA],ORDER)
        self.assertEqual(json.loads(data["current"]),json.loads(WRONG))
        self.assertFalse(events(data,"reconsideration"))
        self.assertTrue(events(data,"model-choice-design")[0]["equivalent"])

    def test_both_broken(self):
        data,r = self.produce("refine",[WRONG,NOTES,"bad","= a 0))\n(assert (= a 1))",
            decide("revise"), EXACT],ORDER)
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))
        self.assertFalse(events(data,"difference"))

    def test_simple_solver_charged(self):
        source = "(declare-const a Int) (assert (= a 5))"
        self.assertEqual(smt.run(source,"simple")["model"],{"a":5})
        self.assertEqual(smt.run(source,"other")["status"],"invalid")
        def undecided(source,*args):
            return smt.run(source,*args) if args else dict(status="unknown")
        _, baseline = self.produce("translate",[WRONG,NOTES,EXACT],ORDER)
        with patch.object(smt,"DEVICE",replace(smt.DEVICE, run=undecided)):
            data,r = self.produce("translate",[WRONG,NOTES,EXACT],ORDER)
        self.assertEqual(len(events(data,"undecided")),2)
        self.assertEqual(r["tools"],baseline["tools"]+2)
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))

    def test_no_comparison_when_private_variable(self):
        out = "(declare-const a Int)(declare-const aux Int)(assert (= a aux))"
        self.assertFalse(refine.assertions(["a"],dict(source=out,result=smt.run(out))))

    def test_sealed_inclusion(self):
        from study_fidelity import coverage
        for expr,expected in [("true",("sat","unsat")),("false",("unsat","sat")),
                              ("(= a 9)",("sat","sat")),("(= a 4)",("unsat","unsat"))]:
            source = "(declare-const a Int) (assert "+expr+")"
            row = coverage(["a"],[dict(a=4)],dict(source=source,result=smt.run(source)))
            self.assertEqual((row["extra"],row["lost"]),expected)

    def test_bind_after_comments_and_commands(self):
        model = "(declare-const a Int)(assert (= a 4))(check-sat)(get-model); ignored"
        self.assertEqual(smt.run(design.bind(model,dict(a=3)))["status"],"unsat")

    def test_both_witnesses_before_details(self):
        text = refine.samples([dict(example=dict(a=n),violated=["x"*3400]) for n in (3,4)])
        self.assertEqual([r["example"]["a"] for r in json.loads(text)],[3,4])

    def test_failed_second_repair_does_not_project_conflict(self):
        data,r = self.produce("refine",[RIGHT,NOTES,EXTRA,EXACT,
            decide("revise",Aonly="unsat",Bonly="sat"),EXTRA,"bad",lab.command("finish")],ORDER)
        self.assertFalse(events(data,"installation"))
        self.assertTrue(events(data,"unresolved"))
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))
