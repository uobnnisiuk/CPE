"""Synthetic duplicate modules. Only the linked inspector executes candidates."""
import unittest
from unittest.mock import patch

from cpe.studio import fragments, instruments


ORDER = dict(kind="library",linkage="dag/1",api=[
    dict(name=name,tests=[dict(args=[[1,2]],expected=total)])
    for name,total in (("size",2),("twice",4))])
REJECTED = dict(verdict="Fail",checked=0,errors=["ValueError function set mismatch"])
SIZE = "def size(xs): return len(xs)\n"
TWICE = "def twice(xs): return 2*size(xs)\n"
GOOD = SIZE+TWICE
WRONG = SIZE+TWICE.replace("2*","3*")


class RepeatedModules(unittest.TestCase):
    def extract(self, text, order=ORDER):
        screen = instruments.incident(order,text)
        self.assertEqual(screen,REJECTED)
        with patch("cpe.studio.linked_worker.inspect",side_effect=AssertionError), \
             patch("cpe.generative.worker.evaluate",side_effect=AssertionError):
            return fragments.first(order,text,screen)

    def test_return_only_first_complete_group_and_reapply_original_screen(self):
        for first,second,expected in ((GOOD,WRONG,"Pass"),(WRONG,GOOD,"Fail")):
            with self.subTest(expected=expected):
                proposal = self.extract(first+"\n# Another attempt\n"+second)
                self.assertEqual(proposal,first)
                again = instruments.incident(ORDER,proposal)
                self.assertEqual((again["verdict"],again["checked"]),(expected,2))

    def test_independent_helper_scopes_and_physical_lines(self):
        first = ("# Source\r\ndef twice(xs): return 2*size(xs)\r\n"
                 "def part_1(xs):\r\n    # 比較\u2028を保持\r\n"
                 "    note = '''line 1\r\n# line 2\r\n'''\r\n"
                 "    return len(xs)\r\n"
                 "def size(xs): return part_2(xs)\r\n"
                 "def part_2(xs): return part_1(xs)  # original\r\n")
        second = SIZE+"def twice(xs): return part_1(xs)\ndef part_1(xs): return 0\n"
        proposal = self.extract(first+second+GOOD)
        self.assertEqual(proposal,first.rstrip()+"\n")
        self.assertEqual(instruments.incident(ORDER,proposal)["verdict"],"Pass")

    def test_arbitrary_interface_count_and_forward_reference(self):
        order = dict(ORDER,api=ORDER["api"][:1])
        first = "def size(xs): return part_1(xs)\ndef part_1(xs): return len(xs)\n"
        self.assertEqual(self.extract(first*3,order),first)
        self.assertEqual(self.extract(SIZE+first,order),SIZE)
        self.assertEqual(self.extract(SIZE*2,order),SIZE)

    def test_never_splice_incomplete_groups_or_borrow_a_helper(self):
        needs = "def twice(xs): return part_1(xs)\n"
        helper = "def part_1(xs): return 4\n"
        for text in (GOOD+SIZE, SIZE+GOOD, GOOD+GOOD+TWICE, SIZE+needs+GOOD+helper,
                     helper+SIZE+needs+SIZE+needs, GOOD+helper+GOOD,
                     SIZE+needs+helper+helper+helper+SIZE+needs):
            with self.subTest(text=text):
                self.assertIsNone(self.extract(text))

    def test_invalid_definitions_in_either_group_disqualify_the_split(self):
        for group in ("@decorator\n"+GOOD, SIZE+"def twice(xs=1): return 4\n",
                      SIZE+"def twice(xs): import os\n", SIZE+"def twice(xs): return twice(xs)\n",
                      SIZE+"def twice(xs): return size(xs)+part_1(xs)\n",
                      SIZE+"def twice(other): return 4\n", SIZE+"def twice(xs): return unknown(xs)\n"):
            for text in (group+GOOD, GOOD+group):
                with self.subTest(text=text):
                    self.assertIsNone(self.extract(text))

    def test_no_removal_of_extra_statements_or_unrequested_interfaces(self):
        for extra in ("pass\n","x = 1\n","'note'\n","import os\n","def outside(xs): return 0\n",
                      "async def size(xs): return 0\n"):
            with self.subTest(extra=extra):
                self.assertIsNone(self.extract(GOOD+extra+GOOD))
        for text in (GOOD,GOOD+"def size(xs): return (",GOOD+GOOD+"\0",
                     GOOD+"def size(xs): return twice()\n"+TWICE):
            self.assertIsNone(fragments.first(ORDER,text,REJECTED))

    def test_gate_rejects_before_local_parsing(self):
        with patch("ast.parse",side_effect=AssertionError):
            for screen in (dict(REJECTED,checked=1),dict(REJECTED,verdict="Inconclusive"),
                           dict(REJECTED,errors=["ValueError unused helper"]),
                           dict(REJECTED,layout={}),dict(REJECTED,errors=REJECTED["errors"]+["extra"])):
                self.assertIsNone(fragments.first(ORDER,GOOD*2,screen))
            for order in (dict(ORDER,kind="writing"),dict(ORDER,linkage=None),
                          dict(ORDER,api=[]),dict(ORDER,api=ORDER["api"]*2)):
                self.assertIsNone(fragments.first(order,GOOD*2,REJECTED))
            for text in (None,"x"*16002,"字"*5400,"<|"+GOOD*2,"\ud800"):
                self.assertIsNone(fragments.first(ORDER,text,REJECTED))
