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
