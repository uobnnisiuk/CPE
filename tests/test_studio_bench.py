from unittest import TestCase
from cpe.plant import Halt, version
from cpe.studio import bench, differential, preserve


class DesignExperiment(TestCase):
    def setUp(self):
        self.old = "def f(xs):\n    return len(xs)\n"
        self.draft = "def f(xs):\n    return sum(xs)\n"
        self.order = dict(kind="maintenance",files={"module.py":self.old},
                          examples=[dict(args=[[1,1]],expected=2)])
        self.plan = dict(op="experiment",input="[[1,1]]", prediction="invalid")

    def test_case_not_prediction_controls_reproduction(self):
        a = bench.observe(self.order,self.plan)
        b = bench.observe(self.order,dict(self.plan,input="[1,1]",prediction="-3"))
        self.assertEqual(a,b)
        self.assertEqual(a["actual"],2)
        self.assertEqual(a["prefixes"][1]["observed"],dict(value=1))
        for invalid in ("[true,true]", "[[1]]", "[[[1,1]]]", "def trial(): return 1"):
            with self.assertRaises(Halt):
                bench.observe(self.order,dict(self.plan,input=invalid))
        self.order["examples"] *= 2
        self.assertIsNone(bench.binding(self.order,self.plan))

    def test_valid_candidate_restores_selected_behavior(self):
        table = bench.options(self.old,self.draft.replace("sum(xs)","sum(xs) + 0 * len(xs)"))
        self.assertEqual(len(table),1)
        result = differential.contrast(self.order,self.draft,self.old,[])
        witness = preserve.witnesses(result)[0]
        checked = bench.retry(self.order,table["p1"]["source"],result,witness)
        self.assertEqual(checked["verdict"],"Pass")
        self.assertEqual(checked["checked"],2+checked["protected"])
        self.assertEqual(bench.retry(self.order,self.draft,result,witness)["verdict"],"Fail")
        with self.assertRaises(Halt):
            bench.retry(self.order,self.old,result,dict(witness,input=[77]))
        self.assertEqual(bench.RETRY.roles,frozenset({"L1"}))

    def test_local_change_must_not_regress_the_incident(self):
        self.order["examples"] = [dict(args=[[5]],expected=5)]
        report = differential.contrast(self.order,self.draft,self.old,[])
        self.assertEqual(bench.retry(self.order,self.old,report,
                         preserve.witnesses(report)[0])["verdict"],"Fail")

    def test_no_freeform_edits_or_reuse_of_mutations(self):
        self.assertFalse(bench.options("def f(xs): return xs.pop()",self.draft))
        self.assertFalse(bench.options(self.draft,self.draft))
        choice = dict(old="x",reuse="y",source="not passed",line=1)
        case = dict(input=[],installed=dict(value=1),candidate=dict(value=0))
        def infer(*_):
            return '{"why":"x","witness":"d1","patch":"modify arbitrary code"}'
        self.assertIsNone(bench.select("","",{"p1":choice},[case],infer))
        self.assertIsNone(bench.select("","",{"p1":choice},[],None))
