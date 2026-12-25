"""Project one shared prototype only through the existing strict instrument."""
from types import SimpleNamespace
import unittest

from cpe.plant import Halt
from cpe.studio import library, redesign


class RedesignTest(unittest.TestCase):
    def test_projection(self):
        names = ["above","below"]
        self.assertFalse(redesign.project("def develop(xs): return (1,)",names))
        self.assertFalse(redesign.project("def develop(xs):\n if xs: return (1,2)\n return 0",names))
        self.assertFalse(redesign.project("def develop(xs): return (1,2)\nraise ValueError",names))
        out = redesign.project("def develop(xs): return (open('no'),2)",names)
        for k in names:
            self.assertEqual(library.diagnose([dict(name=k,tests=[dict(args=[[]],expected=2)])],
                                              out[k])["verdict"],"Fail")

    def test_kept_function_and_repaired_pair(self):
        names = ["above","below","width"]
        entries = [dict(name=k,purpose=k,tests=[dict(args=[[2,4]],expected=v)])
                   for k,v in zip(names,[4,2,2])]
        order = dict(request="Return the requested statistics.",api=entries,files={"task.md":"Read pairs."},
                     kind="library")
        samples = iter(["def above(xs): return 0","def below(xs): return 0","def width(xs): return len(xs)"])
        def infer(node,role,msg,limit):
            if node=="forecast":
                return "{}"
            if node=="implement":
                return next(samples)
            if node=="compare":
                return "Try max and min."
            self.assertEqual(node,"prototype")
            return "def develop(xs):\n    return max(xs), min(xs)"
        cell = SimpleNamespace(mode="reframe",totals=dict(calls=0,output_tokens=0,input_tokens=0,
                               tools=0,repairs=0,reused=0),tool=lambda role,spec,a,b:library.diagnose(a,b),
                               inference_limits=dict(calls=24,tools=16,tokens=70000,output=16000,
                                                     context=4096,per_call=960))
        from unittest.mock import patch
        with patch("cpe.studio.library.rehearsal.route"):
            data = library.run(cell,order,infer,lambda a,b,f,c:f(),lambda code:library.diagnose(entries,code))
        first,second = data["attempts"]
        self.assertEqual(data["terminal"],"submit")
        self.assertEqual(first["parts"]["width"],second["parts"]["width"])
        self.assertTrue(second["revision"]["compiled"])
        self.assertEqual(second["made"],names[:2])
        graph = library.Lineage(**data["trial_graph"])
        graph.check()
        graph.get(second["decision"])
        graph.get(first["checks"]["width"])
        with self.assertRaises(Halt):
            graph.get(first["decision"])
