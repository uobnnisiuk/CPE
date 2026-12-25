"""Synthetic controls for edits. No claim of model effectiveness."""
from types import SimpleNamespace
from unittest.mock import Mock
import unittest

from cpe.plant import Halt, version
from cpe.studio import amend, instruments as io, iterations, prototypes, runtime
from cpe.studio.lineage import Lineage


class Amendment(unittest.TestCase):
    case = dict(kind="writing",request="Provide directions.",files={
        "left.md":"The afternoon tour starts at the south entrance near the tall red sign.",
        "right.md":"The last group must arrive by sunset. Gates close at dusk."})
    question = dict(question="Where and when?",method="Look again",action="new")
    prior = ("Meet the tour guide outside the red door at the southern entrance on the "
             "far side of the showroom where you will find the large sign. [left.md]\n"
             "Staff will help you register and will show you the way inside if necessary. [right.md]\n")
    kept = dict(screen=dict(verdict="Pass"),text=prior)
    fragment = dict(n1=dict(text="The last group must arrive by sunset. [right.md]",refs=["s2"]))

    def test_local_mix(self):
        def join(sequence):
            return amend.combine(self.case,self.kept,self.fragment,self.question,
                                 lambda *args:io.compact(dict(sequence=sequence)))
        for seq in ([],["p1"],["n1"],["p1","n1","n1"],["p1","n2"],["p1",{}]):
            self.assertIsNone(join(seq))
        text,refs,_,_ = join(["p1","n1"])
        self.assertEqual(text.splitlines(),[self.prior.splitlines()[0],self.fragment["n1"]["text"]])
        self.assertEqual(refs,["s2"])
        self.assertFalse(amend.eligible(self.case,dict(self.kept,screen=dict(verdict="Fail"))))

    def test_measured_answer(self):
        order = dict(kind="argument",request="Compare",files={"r.md":"For orientation only."})
        asset = dict(program="model",report=dict(contract=version(order),artifact=version("model"),
                    status="recorded",payload=dict(low=1.25,high=4.5)))
        def answer(*args):
            self.assertNotIn(self.prior,args[2]["text"])
            return '{"lines":[{"sentence":"The lower result was @low."}]}'
        result = amend.propose(order,asset,"Which?",answer)
        self.assertEqual(result,dict(n1=dict(text="The lower result was 1.25.",refs=["low"])))
        self.assertEqual(amend.propose(order,asset,"Which?",
                         lambda *a:'{"lines":[{"sentence":"@other"}]}'),{})
        with self.assertRaises(Halt):
            amend.propose(dict(order,request="Changed"),asset,"Which?",answer)

    def test_lifecycle(self):
        cell = SimpleNamespace(mode="amend",log=Mock(),inference_limits=runtime.LARGE,
            totals=dict(calls=0,tools=0,input_tokens=0,output_tokens=0,repairs=0))
        cell.tool = lambda role,device,*args:prototypes.experiment(*args)
        extract = io.compact(dict(passages=list(self.case["files"].values())))
        response = io.compact(dict(lines=[dict(sentence="The last group must arrive by sunset.",
                                               sources=["s2"])]))
        calls = iter([("draft",self.prior),("scope",io.compact(self.question)),
                      ("extract",extract),("resolve",response),("fit",'{"sequence":["p1","n1"]}'),
                      ("select",'{"choice":"A"}'),("scope",io.compact(dict(self.question,action="finish")))])
        def infer(name,*args):
            expected,reply = next(calls)
            self.assertEqual(name,expected)
            cell.totals["calls"]+=1
            return reply
        data = iterations.run(cell,self.case,infer,lambda a,b,f,d:f(),lambda t:io.incident(self.case,t))
        self.assertEqual(len(data["attempts"]),2)
        first,second = data["attempts"]
        self.assertEqual(second["text"].splitlines()[0],self.prior.splitlines()[0])
        self.assertEqual(second["text"].splitlines()[1],self.fragment["n1"]["text"])
        g = Lineage(**data["trial_graph"])
        dev = second["development"]
        self.assertEqual(g.get(dev["assembly"])["parents"][-2:],
                         [dev["finding"]["fragment"],first["candidate"]])
        self.assertEqual(g.get(dev["finding"]["fragment"])["parents"][-1],dev["origin"])
        self.assertEqual(first["text"],self.prior)
        self.assertEqual(runtime.allocation("amend"),runtime.allocation("frontier"))
        g.check()

    def test_change_representation_only_for_unavailable_trial(self):
        order = dict(kind="argument",request="Demonstration",files={"test.md":"Test"})
        view = {"attempts":[dict(action="new",status="unavailable"),dict(action="fresh")]}
        self.assertTrue(amend.stalled(view,order))
        self.assertFalse(amend.stalled(view,self.case))
        self.assertFalse(amend.stalled(dict(view,observed="data"),order))
        self.assertFalse(amend.stalled(dict(attempts=[dict(action="new",status="recorded")]),order))
        raw = io.compact(dict(steps=[dict(name="amount",expression="14-5"),
                                     dict(name="scale",expression="amount / 2")]))
        source = amend.narrow("given",lambda *x:raw)
        result = prototypes.experiment(order,source)
        self.assertEqual(result["payload"],{"amount":9,"scale":4.5})
        self.assertEqual(result["runs"],2)
        for expr in ("amount", "min(1,2)", "'hello'", "1;return 1", "4**10", "1 +", "True"):
            self.assertEqual(amend.formula(io.compact(dict(steps=[dict(name="x",expression=expr)]))),"")

    def test_no_empty_unit_or_swapped_base(self):
        g = Lineage()
        value = dict(text=version(self.prior),number=1)
        ref = g.put("candidate",value,scope="this version")
        kept = dict(self.kept,candidate=ref,number=1)
        amend.bound(g,kept,1)
        with self.assertRaises(Halt):
            amend.bound(g,dict(kept,text="Different"),1)
        with self.assertRaises(Halt):
            amend.bound(g,kept,2)
        self.assertEqual(amend.units(self.case,"X\n\nY"),["X","Y"])
