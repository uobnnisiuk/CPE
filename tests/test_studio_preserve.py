from types import SimpleNamespace
from unittest import TestCase

from cpe.plant import encode, Halt
from cpe.studio import differential, preserve, semantic, session
from cpe.studio.lineage import Lineage


class Preservation(TestCase):
    def test_witness_bounded_and_oriented(self):
        sample = dict(input=[1], original={"value":1}, alternative={"value":0}, equal=False)
        data = dict(status="disagreement",comparisons=[
            dict(sample,equal=None), dict(sample,equal=True),
            dict(sample,input=["a"*1300]),sample])
        self.assertEqual(preserve.witnesses(data),
                         [dict(input=[1],installed={"value":0},candidate={"value":1})])
        data["status"] = "unavailable"
        self.assertFalse(preserve.witnesses(data))

    def test_review_cannot_invent_witness_or_authorize(self):
        def call(**kwargs):
            return preserve.review("request","draft",[{"example":2}],lambda *_:encode(kwargs).decode())
        args = dict(reason="scope",correction="fix")
        self.assertIsNone(call(witness="p2",**args))
        self.assertIsNone(call(witness="p1",permit=True,**args))
        self.assertIsNone(call(witness="p1",reason="?",correction=""))
        self.assertEqual(call(witness="none",**args)["action"],"keep")
        self.assertEqual(call(witness="p1",**args)["difference"],dict(example=2))
        self.assertIsNone(preserve.review("x","y",[{"example":"<|"}],None))
        self.assertIsNone(preserve.review("x","y",[],None))

    def test_public_contract_does_not_supply_oracle(self):
        def samples(a,x):
            return preserve.probes(dict(examples=[dict(args=[a],expected=x)]))
        self.assertEqual(samples([5],30),samples([5],None))
        self.assertNotEqual(samples([5],30),samples(["5"],30))
        self.assertEqual(samples([],0),[])

    def inspect(self,tools=3,failing=False,agree=False):
        original = "def f(xs):\n    return len(xs)\n"
        draft = original if agree else "def f(xs):\n    return 0\n"
        order = dict(kind="maintenance",request="Preserve counts.",files={"module.py":original},
                     examples=[dict(args=[[]],expected=0)])
        result = dict(verdict="Pass")
        ws = session.Workspace()
        ws.save(draft,result)
        material = dict(current=draft,first=draft,workspace=ws.__dict__,terminal="checked",diagnostic=result)
        cell = SimpleNamespace(mode="mirror",inference_limits=dict(calls=2,tools=tools,output=960,tokens=6400),
                               totals=dict(calls=0,tools=0,output_tokens=0,input_tokens=0,
                                           plan_calls=0,repairs=0),
                               plan_ceiling=4, log=SimpleNamespace(send=lambda *a,**kw:None),
                               tool=lambda role,spec,*args: differential.contrast(*args))
        def infer(op, role, msg, cap):
            if op=="check-preservation":
                return '{"witness":"p1","reason":"counts","correction":"restore"}'
            self.assertEqual(op,"correct")
            return original
        return semantic.revisit(cell,order,material,infer,lambda op,role,fn,context:fn(),
                                lambda text:dict(verdict="Fail") if failing else result)

    def test_actual_observation_and_rollback(self):
        self.assertEqual(self.inspect(2)["reasoning"]["outcome"],"reserve")
        self.assertEqual(self.inspect(agree=True)["reasoning"]["outcome"],"no usable divergence")
        refused = self.inspect(failing=True)
        self.assertEqual(refused["first"],refused["current"])
        self.assertEqual(refused["reasoning"]["outcome"],"public regression, retain")
        accepted = self.inspect()
        trace = accepted["reasoning"]
        self.assertEqual(trace["outcome"],"revised")
        graph = Lineage(**trace["graph"])
        graph.check()
        self.assertNotEqual(accepted["first"],accepted["current"])
        for ref,n in graph.nodes.items():
            if n["kind"]=="reference":
                graph.get(ref)
            if n["kind"] in ("observation","interpretation"):
                with self.assertRaises(Halt):
                    graph.get(ref)
