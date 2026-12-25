import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace

from cpe.plant import Halt, version
from cpe.studio import instruments as io, iterations, prototypes as p, runtime
from cpe.studio.lineage import Lineage


class Experiments(unittest.TestCase):
    code = dict(kind="maintenance",request="Test",files={"module.py":"def f(xs):\n    return xs\n",
                "rule.md":"Two groups"},examples=[dict(args=[[1,2]],expected=[3])])
    stage = "def stage(xs):\n    return [x+1 for x in xs]\n"

    def test_join_and_run(self):
        report = p.experiment(self.code,self.stage)
        self.assertEqual(report["payload"],dict(observed=[[2,3]],matches=[False]))
        source = p.join(self.code,self.stage,"def finish(partial):\n    return partial[1:]\n")
        self.assertEqual(io.incident(self.code,source)["verdict"],"Pass")
        for bad in ("def f(partial):\n    return partial", "pass", "def finish(partial):\n    return 0"):
            with self.assertRaises(p.BadLink):
                p.join(self.code,self.stage,bad)
        broken = "def stage(xs):\n    if xs: return xs\n    return []"
        with self.assertRaises(p.BadLink):
            p.join(self.code,broken,"def finish(partial):\n    return partial")

    def test_measurement_is_not_approval(self):
        for prog in ("import os", "def stage(xs):\n    xs.clear()\n    return xs"):
            self.assertEqual(p.experiment(self.code,prog)["status"],"unavailable")
        with patch.object(p.differential,"_observe",side_effect=[([dict(value=1)],None),([dict(value=True)],None)]):
            self.assertIsNone(p.measure(self.code,self.stage))
        r = p.experiment({"kind":"argument"},"def trial(xs):\n    return {'n': 2+3}")
        self.assertEqual(p.bind_values("value @n.",r["payload"]),("value 5.",["n"]))
        with self.assertRaises(p.BadLink):
            p.bind_values("value @other",r["payload"])

    def test_bind_unique_sources(self):
        order = dict(kind="writing",files={"a.md":"shared fact. Plain blue.", "b.md":"shared fact. Grey wool."})
        raw = '{"passages":["shared fact","Plain blue.","Grey wool.","wrong quote"]}'
        index = p.experiment(order,raw)["payload"]
        self.assertEqual(len(index),2)
        self.assertEqual(p.paragraphs('{"lines":[{"sentence":"Text.","source":"s2"}]}',index),
                         ("Text. [b.md]",["s2"]))
        with self.assertRaises(p.BadLink):
            p.paragraphs('{"lines":[{"sentence":"Text. [a.md]","source":"s2"}]}',index)

    def test_reuse_and_retire(self):
        for action in ("reuse","fresh"):
            cell = SimpleNamespace(mode="discover",log=Mock(),times=[],inference_limits=runtime.EXTENDED,
                       totals=dict(calls=0,tools=0,input_tokens=0,output_tokens=0,repairs=0))
            cell.tool = lambda who,spec,*args:p.experiment(*args)
            scope = '{"question":"part","method":"measure","action":"%s"}'
            answers = iter(["def f(xs):\n    return []",scope%"new",self.stage,
                            "    return partial",scope%action,
                            "    return partial[1:]" if action=="reuse" else "def f(xs):\n    return [3]"])
            result = iterations.run(cell,self.code,lambda *args:next(answers),lambda a,b,f,d:f(),
                                    lambda text:io.incident(self.code,text))
            self.assertEqual(result["terminal"],"submit")
            graph = Lineage(**result["trial_graph"])
            graph.check()
            previous = result["attempts"][1]["development"]
            if action=="reuse":
                self.assertEqual(previous["lease"],result["attempts"][2]["development"]["lease"])
                self.assertEqual(graph.get(previous["lease"])["value"],previous["origin"])
            else:
                with self.assertRaises(Halt):
                    graph.get(previous["lease"])
                self.assertEqual(graph.get(previous["origin"])["kind"],"measurement")

    def test_irrecoverable_projection(self):
        case = dict(self.code,examples=[*self.code["examples"],dict(args=[[1]],expected=[1])])
        self.assertEqual(p.collision(case,dict(observed=[[],[]])),[1,2])
        self.assertIsNone(p.collision(case,dict(observed=[[1],[True]])))
        self.assertIsNone(p.collision(dict(case,examples=2*self.code["examples"]),dict(observed=[0,0])))
        for body in ("partial = []\n    return partial","return xs + partial",
                     "return [partial for partial in partial]"):
            with self.assertRaises(p.BadLink):
                p.join(case,self.stage,"def finish(partial):\n    "+body)
        cell = SimpleNamespace(mode="discover",log=Mock(),times=[],inference_limits=runtime.EXTENDED,
                   totals=dict(calls=0,tools=0,input_tokens=0,output_tokens=0,repairs=0))
        cell.tool = lambda who,spec,*args:p.experiment(*args)
        requested = []
        def infer(node, layer, msg, limit):
            requested.append(node)
            if node=="scope":
                if requested.count("scope")==2:
                    self.assertNotIn("834567",msg["text"])
                    self.assertIn("collision",msg["text"])
                    self.assertNotIn("reuse",msg["schema"]["properties"]["action"]["enum"])
                    return '{"question":"why","method":"other","action":"fresh"}'
                return '{"question":"why","method":"split","action":"new"}'
            if node=="prototype":
                self.assertIn("Public examples",msg["text"])
                return "    return [834567]"
            if node=="rebuild" and requested.count("scope")==1:
                self.assertIn("examples 1 and 2",msg["text"])
                return "def f(xs):\n    return []"
            return ("def f(xs):\n    return [sum(xs)]" if node=="rebuild" else "def f(xs):\n    return [0]")
        data = iterations.run(cell,case,infer,lambda a,b,f,d:f(),lambda text:io.incident(case,text))
        self.assertNotIn("complete_stage",requested)
        self.assertEqual(data["terminal"],"submit")
        self.assertEqual(len(data["trial_graph"]["withdrawals"]),1)

    def test_intermediate_table(self):
        from cpe.studio import compose, partial
        prefix = ("def trial(_adapter_input):\n    table = {}\n    for i in range(3):\n"
                  "        table[(i,i+1)] = i*i\n")
        self.assertIsNone(partial.instrument(prefix))
        self.assertIsNone(partial.instrument(prefix+"        table["))
        plan = partial.instrument(prefix+"    return {'unfinished':")
        self.assertEqual(plan["through"],4)
        result = compose.explore(plan["source"])
        report = partial.report({"kind":"argument"},plan["source"],result)
        self.assertEqual(report["labels"]["r3"],"(2, 3)")
        self.assertEqual(report["payload"],dict(r1=0,r2=1,r3=4))
        with self.assertRaises(Halt):
            partial.report({"kind":"argument"},prefix,result)
        for rows in ([],[["a",3],["a",4]],[["a",True]],[["a","bad"]]):
            bad = dict(result,result=rows)
            self.assertEqual(partial.report({"kind":"argument"},plan["source"],bad)["status"],
                             "unavailable")
        unsafe = partial.instrument(prefix.replace("i*i","open('no')")+"    return {")
        self.assertEqual(compose.explore(unsafe["source"])["status"],"unavailable")

    def test_occlude_only_display_not_binding(self):
        from cpe.studio import discovery
        order = dict(kind="argument", files={"a.md":"Material."},request="Explain.")
        source = "def trial(xs):\n    return {'count': 7 * 9}"
        asset = dict(report=p.experiment(order,source),program=source)
        calls = []
        def infer(_, __, msg, cap):
            calls.append(msg["text"])
            return "The total is @count."
        for hide in (False,True):
            raw,refs,_ = discovery.integrate(order,asset,infer,hide_values=hide)
            self.assertEqual((raw,refs),("The total is 63.",["count"]))
        self.assertIn("63",calls[0])
        self.assertEqual(calls[1],calls[0].replace("63",'"?"'))
