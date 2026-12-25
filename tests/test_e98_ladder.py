"""Only sandbox measurements travel up the derivation tree."""
import json
import unittest
from types import SimpleNamespace

from cpe.plant import Halt, version
from cpe.studio import ladder, prototypes, runtime
from cpe.studio.lineage import Lineage


class Prerequisite(unittest.TestCase):
    order = dict(kind="argument",files={"brief.md":"sample"},request="outer")
    rows = [dict(name="u",expression="4 + 3",value=7)]

    def test_executable_chain(self):
        source = ladder.compile_extension(self.rows,[dict(name="v",expression="u * 2")])
        report = prototypes.experiment(self.order,source)
        result,used = ladder.observations(self.order,self.rows,source,report)
        self.assertEqual(result[-1]["value"],14)
        self.assertEqual(used,["u"])
        for bad in (dict(report,contract="x"),dict(report,payload={"u":6,"v":12})):
            with self.assertRaises(Halt):
                ladder.observations(self.order,self.rows,source,bad)

    def test_no_binding_drift(self):
        for name,expr in [("u","u+1"),("new","v+1"),("new","1"),
                          ("prior","1+2"),("new","print(7)")]:
            self.assertFalse(ladder.compile_extension(self.rows,[dict(name=name,expression=expr)]))
        self.assertEqual(ladder.render("@prior\nUse @u","X",self.rows),("X\nUse 7\n",True,["u"]))
        self.assertIsNone(ladder.render("@prior\n@prior","X",self.rows))
        self.assertIsNone(ladder.render("@missing","X",self.rows))

    def test_two_returns_and_invalidation(self):
        graph = Lineage()
        root = graph.put("order",version(self.order),scope="fixed")
        qs = iter(["middle","inner"])
        calculations = iter([("u","4+3"),("v","u*2"),("w","v-1")])
        responses = iter(["base @u","@prior\nthen @v","@prior\nfinally @w"])
        def generate(op,role,msg,cap):
            if op=="reduce":
                return json.dumps(dict(route="reduce",question=next(qs),relevance="needed"))
            if op=="calculate":
                k,expr = next(calculations)
                return json.dumps(dict(steps=[dict(name=k,expression=expr)]))
            self.assertEqual(op,"answer")
            return next(responses)
        calls,tools = [],[]
        def infer(*args):
            result = generate(*args)
            calls.append((args,result))
            return result
        def measure(role,need,*args):
            result = prototypes.experiment(*args)
            tools.append(dict(device=prototypes.DEVICE.identity,inputs=version(args),result=result))
            return result
        cell = SimpleNamespace(tool=measure)
        text,msg,record = ladder.develop(cell,self.order,[{}],None,graph,root,
                                         infer,lambda op,role,f,c:f())
        self.assertEqual(text,"base 7\nthen 14\nfinally 13\n")
        self.assertEqual(runtime.allocation("ladder"),runtime.allocation("align"))
        frames = record["finding"]["frames"]
        self.assertEqual(len(frames),3)
        from study_discovery import trace_ladder
        def replay(plan,events):
            pending = iter(calls)
            def call(*args):
                want,raw = next(pending)
                self.assertEqual(want,args)
                return raw
            return trace_ladder(self.order,graph,root,plan,events,call)
        checked,_,_,metrics = replay(record["finding"],tools)
        self.assertEqual(checked,text)
        self.assertEqual((metrics["dependencies"],metrics["kept"]),(2,2))
        with self.assertRaises(Halt):
            replay(dict(record["finding"],frames=frames[::-1]),tools)
        with self.assertRaises(Halt):
            replay(record["finding"],tools[::-1])
        graph.withdraw(frames[0]["measurement"],"counterexample")
        graph.check()
        with self.assertRaises(Halt):
            graph.get(record["assembly"])
        graph.get(root)

    def test_no_inferred_knowledge_from_unavailable_trial(self):
        source = ladder.compile_extension(self.rows,[dict(name="v",expression="u/0")])
        report = prototypes.experiment(self.order,source)
        self.assertEqual(ladder.observations(self.order,self.rows,source,report),(self.rows,[]))
        self.assertIsNone(ladder.smaller(self.order,"outer",["outer"],
            lambda *args:json.dumps(dict(route="reduce",question="OUTER",relevance="cycle"))))

    def test_retry_cannot_use_withheld_rows(self):
        def trial(reply):
            graph = Lineage()
            root = graph.put("order",version(self.order),scope="fixed")
            stream = iter(['{"route":"direct","question":"","relevance":""}',
                           '{"steps":[{"name":"u","expression":"4 + 3"}]}',
                           "invalid @no_such_field",reply])
            cell = SimpleNamespace(tool=lambda role,need,*args:prototypes.experiment(*args))
            _,_,record = ladder.develop(cell,self.order,[{}],None,graph,root,
                                         lambda *args:next(stream),lambda op,role,f,c:f())
            return graph.get(record["finding"]["frames"][0]["answer"])["value"]
        for reply in ("@u","@prior"):
            with self.assertRaises(Halt):
                trial(reply)
        value = trial("fresh reply")
        self.assertTrue(value["observations"])
        self.assertTrue(value["fresh"])
        self.assertFalse(value["shown"] or value["shown_child"] or value["bindings"])
