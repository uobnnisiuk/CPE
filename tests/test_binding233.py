"""Local value renaming on rejected source, followed by normal isolated screening."""
import ast
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

from cpe.studio import binding, instruments, salvage
from study_outcome import receipts


ROOT = Path(__file__).resolve().parents[1]
ORDER = dict(kind="library",linkage="dag/1",api=[
    dict(name=name,tests=[dict(args=[[1,2]],expected=n)])
    for name,n in (("size",2),("twice",4),("again",2))])
FAIL = dict(verdict="Fail",checked=0,errors=["ValueError function reference"])
FIRST = "def size(xs): return len(xs)\n"
LAST = "def again(xs): return size(xs)\n"


def module(body):
    return FIRST+"def twice(xs):\n    "+body.replace("\n","\n    ")+"\n"+LAST


class LocalNames(unittest.TestCase):
    def recover(self, source):
        draft = dict(text=source,screen=instruments.incident(ORDER,source))
        self.assertEqual(draft["screen"],FAIL)
        saved = deepcopy(draft)
        with patch("cpe.studio.linked_worker.inspect",side_effect=AssertionError), \
             patch("cpe.generative.worker.evaluate",side_effect=AssertionError):
            (edit,body), = binding.separate(ORDER,draft)
        self.assertEqual(saved,draft)
        self.assertEqual(instruments.incident(ORDER,body)["verdict"],"Pass")
        return edit,body

    def test_comprehension_and_lambda_use_outer_local_without_rebinding(self):
        def source(name):
            return module("# size is data here\nlabel = '例 size'; "+name+
                          " = sorted(xs, key=lambda x: x)\nreturn sum(len("+name+
                          ") for x in "+name+")").replace("\n","\r\n")
        self.assertFalse(list(salvage.unshadow(ORDER,dict(text=source("size"),screen=FAIL))))
        edit,body = self.recover(source("size"))
        self.assertEqual(body,source("local_size"))
        self.assertEqual(edit,dict(kind="local",names=[dict(function="twice",old="size",new="local_size")]))

    def test_self_shadowing_still_preserves_other_call_sites(self):
        text = module("return 2*size(xs)").replace(FIRST,"def size(xs): size = len(xs); return size\n")
        _,body = self.recover(text)
        old, = salvage.unshadow(ORDER,dict(text=text,screen=FAIL))
        self.assertEqual(ast.dump(ast.parse(body)),ast.dump(ast.parse(old[1])))
        self.assertEqual(body.count("return size(xs)"),1)
        self.assertIn("return 2*size(xs)",body)

    def test_multiple_names_use_distinct_bindings(self):
        edit,body = self.recover(module("size = len(xs)\nagain = size\nreturn again+size"))
        self.assertEqual({e["new"] for e in edit["names"]},{"local_size","local_again"})
        self.assertIn("local_again = local_size",body)

    def test_skip_unproved_locals_capture_shadowing_or_changed_literals(self):
        for body in ("return size", "if xs: size = 2\nreturn size", "size = size + 1\nreturn size",
                     "size = size(xs)\nreturn size", "size = xs\nreturn size(xs)",
                     "size = len(xs)\nreturn [size for size in xs]",
                     "size = len(xs)\nreturn [x for x,size in xs]",
                     "size = xs\nreturn sorted(xs,key=lambda size: size)",
                     "size = xs\nreturn sorted(xs,key=lambda local_size: local_size)",
                     "size = xs\nreturn local_size", "size = xs\nlocal_size = 2\nreturn size",
                     "size = xs\nreturn f'{size=}'", "size = 1\nfor size in xs: pass\nreturn size",
                     "global size\nsize = 1\nreturn size", "size = 1\nreturn size + unknown"):
            with self.subTest(body=body):
                self.assertFalse(list(binding.separate(ORDER,dict(text=module(body),screen=FAIL))))

    def test_no_other_contract_or_dependency_repairs(self):
        source = module("size = xs\nreturn len(size)*2")
        for text in (source+FIRST,source+"pass\n",source+"def part_1(xs): return 1\n",
                     source.replace(FIRST,""),"@wrap\n"+source,source.replace("twice(xs)","twice(xs=1)"),
                     source.replace(LAST,"def again(xs): return size\n"),
                     source.replace(LAST,"def again(xs): return size(xs,xs)\n"),
                     source.replace(FIRST,"def size(xs): return again(xs)\n"),
                     source.replace("size = xs","import os; size = xs"),
                     module("size = xs\ndef inner(xs): return size\nreturn 1"),
                     module("size = xs\nreturn open(size)"),source+"("):
            with self.subTest(text=text):
                self.assertFalse(list(binding.separate(ORDER,dict(text=text,screen=FAIL))))

    def test_bound_and_screen_gate_precede_parsing(self):
        source = module("size = xs\nreturn size")
        with patch("ast.parse",side_effect=AssertionError):
            for screen in (dict(FAIL,checked=1),dict(FAIL,errors=["ValueError unused helper"]),
                           dict(FAIL,verdict="Inconclusive"),dict(FAIL,layout={})):
                self.assertFalse(list(binding.separate(ORDER,dict(text=source,screen=screen))))
            for order in (dict(ORDER,kind="writing"),dict(ORDER,linkage=None)):
                self.assertFalse(list(binding.separate(order,dict(text=source,screen=FAIL))))
            for text in ("x"*8193,"字"*2800,source+"# <|",None):
                self.assertFalse(list(binding.separate(ORDER,dict(text=text,screen=FAIL))))

    def test_first_eligible_e232_controls_are_screenable(self):
        for mode,step in zip(("baseunita","baseunitb","basealonea","basealoneb"),(2,2,2,4)):
            with self.subTest(mode=mode):
                order,book,_ = receipts(ROOT/"records/e232",mode,"q1")
                n,text = next((d["number"],body) for d in book["attempts"]
                              for edit,body in binding.separate(order,d))
                self.assertEqual(n,step)
                result = instruments.incident(order,text)
                self.assertEqual(result["checked"],sum(len(a["tests"]) for a in order["api"]))
                self.assertEqual(result["verdict"],"Pass" if mode=="baseunitb" else "Fail")
