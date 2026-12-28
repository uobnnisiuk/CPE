"""Synthetic replies only. Exercise the real solver, isolated workbench and replay."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cpe.plant import decode, encode, read, version
from cpe.studio import forward
from cpe.studio.comparison import Comparison
from cpe.studio.runtime import adapter, produce, verify


class ForwardTests(unittest.TestCase):
    roles = '{"route":"solve","meaning":"NOTE_MARKER","relations":"positive"}'
    even = "    return 0 < x <= 6 and x % 2 == 0"

    def run_case(self, mode, replies, draft=None):
        draft = draft or {"x":0}
        order = dict(kind="design", fields=list(draft), request="Send a permitted design.",
                     files={"note.md":"Choose a positive even x up to 6. If present, y is 0 or 1."})
        answers = [encode(draft).decode(), self.roles, *replies]
        device = adapter(mode)
        messages = []

        def generate(message, limit, seed, timeout):
            messages.append(message)
            return dict(text=answers[len(messages)-1], input=100, output=15,
                        prompt=version(device.prompt(message)), limit=False, seed=seed)

        with TemporaryDirectory() as tmp, patch.object(Comparison,"__enter__",return_value=device), \
                patch.object(Comparison,"__exit__",return_value=False), \
                patch.object(device,"count",return_value=100), \
                patch.object(device,"generate",side_effect=generate):
            root = Path(tmp)/"cell"
            raw = encode(order)
            stats = produce(root,raw,mode)
            self.assertEqual(stats["calls"],len(answers))
            self.assertEqual(stats["status"],"Review")
            self.assertEqual(stats,verify(root,raw,mode))
            data = decode(read(root/"runs/job/g3.json"))["material"]
        measurements = [n["value"] for n in data["trial_graph"]["nodes"].values()
                        if n["kind"]=="measurement"]
        return decode(data["current"].encode()),messages,measurements

    def test_forward_after_failed_formulation(self):
        for formula in ("= x","< 1 0))"):
            with self.subTest(formula=formula):
                row,m,obs = self.run_case("baseforwarda",
                    [formula,self.even,"    return [[3], [4], [2]]"])
                self.assertEqual(row,{"x":4})
                self.assertEqual(m[-1]["start"],"def build(xs):\n")
                self.assertNotIn("NOTE_MARKER",m[-1]["text"])
                self.assertNotIn(self.even,m[-1]["text"])
                repeat, = [v for v in obs if v["entry"]=="probe" and v["xs"]==[4]]
                self.assertIs(repeat["result"]["value"],True)
                self.assertEqual(repeat["files"],{"probe.py":version(m[3]["start"]+self.even)})

    def test_recombine_before_building(self):
        formula = "or (= x 1) (= x 2))) (assert (= y 1))"
        draft = {"x":0,"y":0}
        row,_,_ = self.run_case("baseforwarda",[formula,"    return x == 2 and y == 0"],draft)
        self.assertEqual(row,{"x":2,"y":0})
        row,_,_ = self.run_case("baseforwarda",[formula,"    return x == 4 and y == 1",
                                               "    return [[4, 0], [4, 1]]"],draft)
        self.assertEqual(row,{"x":4,"y":1})

    def test_fresh_stops_on_draft_or_unique_match(self):
        row,_,_ = self.run_case("basefresha",[self.even],{"x":4})
        self.assertEqual(row,{"x":4})
        row,_,_ = self.run_case("basefresha",[self.even,'{"x":[1,2,3]}'])
        self.assertEqual(row,{"x":2})

    def test_shared_error_still_requires_review(self):
        # Both programs omit the parity condition. Rechecking cannot repair it.
        row,_,_ = self.run_case("baseforwarda",["= x","    return x > 0","    return [[3]]"])
        self.assertEqual(row,{"x":3})

    def test_fresh_precedence(self):
        for axis,rows,expected in [
            ([4,2],[[2],[4]],4),      # Keep the first grid match if corroborated.
            ([4,2],[[6],[2]],2),      # Prefer agreement within the grid.
            ([4,2],[[6],[1]],4),      # An outside proposal cannot displace a grid match.
            ([4,2],[],4),
            ([1,3],[[3],[6]],6),      # No grid support, allow a checked outside proposal.
            ([1,3],[[1]],0),
        ]:
            with self.subTest(axis=axis,rows=rows):
                row,m,_ = self.run_case("basefresha",[self.even,encode({"x":axis}).decode(),
                                                      "    return "+repr(rows)])
                self.assertEqual(row,{"x":expected})
                self.assertEqual(m[-1]["start"],"def build(xs):\n")

    def test_no_installation_without_valid_recheck(self):
        for checker,body in [
            (self.even,"    return [[2], [True]]"),
            (self.even,"    xs.append(2)\n    return [[2]]"),
            ("    return 1 if x else False","    return [[2]]"),
            # Reject changes to the measured input even inside a batch.
            ("    if x:\n        xs.append(0)\n    return x == 2","    return [[2]]"),
        ]:
            with self.subTest(checker=checker,body=body):
                row,_,_ = self.run_case("baseforwarda",["= x",checker,body])
                self.assertEqual(row,{"x":0})

    def test_separate_checks_narrow_only_the_multiple_matches(self):
        for body,want in [
            ('    return {"s0": x > 2}',4),
            ('    return {"s0": x == 1}',2), # It cannot override a prior exclusion.
            ('    return {"s0": 1}',2),
            ('    return {"other": x == 4}',2),
        ]:
            row,msg,obs = self.run_case("baseclausesa",
                [self.even,'{"x":[1,2,4]}',body])
            self.assertEqual(row,{"x":want})
            self.assertIn("def audit(xs)",msg[-1]["start"])
            self.assertNotIn(self.even,msg[-1]["text"])
            self.assertCountEqual([v["xs"] for v in obs],[[0],[want]])
        row,msg,_ = self.run_case("baseclausesb",[self.even,'{"x":[2,3]}'])
        self.assertEqual(row,{"x":2})
        self.assertEqual(len(msg),4)
        row,msg,_ = self.run_case("baseclausesb",[self.even,'{"x":[1,3]}',"    return [[4]]"])
        self.assertEqual(row,{"x":4})
        self.assertEqual(msg[-1]["start"],"def build(xs):\n")

    def test_isolated_property_changes_choice_and_rechecks(self):
        for expr,want in [("{'r':x>2}",4),("{'a':x>2,'b':x>3}",2),("{'z':False}",2)]:
            row,msg,obs = self.run_case("basecontrasta",
                [self.even,'{"x":[1,2,4]}',"    return "+expr])
            self.assertEqual(row,{"x":want})
            self.assertIn("def rules(xs)",msg[-1]["start"])
            self.assertNotIn(self.even,msg[-1]["text"])
            old = {"probe.py":version(msg[2]["start"]+self.even)}
            self.assertCountEqual([r["xs"] for r in obs if r["files"]==old],[[0],[want]])
        for replies,want in [([self.even,'{"x":[1,2]}'],2),
                             ([self.even,'{"x":[1,3]}',"    return [[6]]"],6)]:
            self.assertEqual(self.run_case("basecontrastb",replies)[0],{"x":want})

    def test_recompute_one_supported_claim(self):
        draft = dict(x=3,y=4)
        for body,want in [("{'y':x*2}",6), ("{'y':y+1}",4), ("{'y':True}",4),
                          ("{'y':12}",4), ("{'x':1,'y':2}",4), ("{}",4)]:
            row,msg,obs = self.run_case("basepredicta",
                ["    return 0<x<8 and 2<y<10","    return "+body],draft)
            self.assertEqual(row,dict(x=3,y=want))
            self.assertNotIn("2<y<10",msg[-1]["text"])
            self.assertNotIn("NOTE_MARKER",msg[-1]["text"])
        row,msg,_ = self.run_case("basepredictb",["    return x==3 and y==4"],draft)
        self.assertEqual((row,len(msg)),(draft,3))
        row,msg,_ = self.run_case("basepredictb",[self.even,'{"x":[1,2,3]}'])
        self.assertEqual(row,{"x":2})

    def test_empty_distinct_from_unobserved(self):
        order = dict(fields=["x"])
        self.assertEqual(forward.proposals(order,dict(ok=True,value=[])),[])
        self.assertIsNone(forward.proposals(order,dict(ok=False,value=[])))
        for value in ([[1,2]],[[1000001]],[[1]]*33):
            self.assertIsNone(forward.proposals(order,dict(ok=True,value=value)))
