"""Exercise scope choices through the linked inspector and the original retention gate."""
from copy import deepcopy
from pathlib import Path
import unittest

import test_e107 as lab
from test_construct import events
from cpe.plant import version
from cpe.studio import branching, construct, runtime
from study_outcome import receipts
from study_prefix223 import assemble


ROOT = Path(__file__).resolve().parents[1]
STYLES = ("redirect", "evidence")
ORDER = deepcopy(lab.ORDER)
ORDER["api"][1]["tests"].append(dict(args=[[1]], expected=2))
HELD = "def size(xs): return len(xs)\ndef twice(xs): return 4"
REJECTED = "    return 2"
FIX = "    return 2*size(xs)"


class SubjectChoice(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_complement_and_information_are_separate(self):
        for style in STYLES:
            with self.subTest(style=style):
                d,s = self.produce("base"+style+"a", [HELD,REJECTED,FIX], ORDER)
                self.assertEqual((s["status"],s["calls"]),("Review",3))
                a,b,c = d["attempts"]
                self.assertEqual([t["trace"]["passed"] for t in (a,b,c)],
                                 [[1,2],[1,3],[1,2,3]])
                self.assertEqual((b["selected"],c["base"],c["selected"]),(1,1,3))
                self.assertEqual(a["sources"]["size"],c["sources"]["size"])
                row, = events(d,"subject")
                self.assertEqual((row["reason"],row["target"],row["source"],row["active"]),
                                 ("complement","twice",2,1))
                self.assertEqual((row["held_only"],row["other_only"]),([1],[2]))
                self.assertEqual(row["shown"],"both" if style=="evidence" else "none")
                self.assertNotIn("Two fallible drafts",self.messages[1])
                if style=="redirect":
                    self.assertEqual(self.messages[1],self.messages[2])
                else:
                    for text in ("installed draft: [1]", "rejected draft: [2]",
                                 "return 4","return 2"):
                        self.assertIn(text,self.messages[2])
                    self.assertNotIn("return len(xs)",self.messages[2])
                self.assertIsNone(construct.next_subject(a,[a,b],{("twice",(1,),(2,))}))

    def test_give_cases_or_omit_whole_packet(self):
        d,_ = self.produce("baseevidencea",[HELD,REJECTED,FIX], ORDER)
        a,b,_ = d["attempts"]
        choice, = events(d,"subject")
        # Budget bytes, including non-ASCII source text. Never clip a definition.
        long = deepcopy(a)
        long["units"]["twice"] = "def twice(xs): return '"+"字"*2200+"'"
        kind,text = construct.excerpts(long,b,choice,dict(text="order"))
        self.assertEqual(kind,"cases")
        self.assertIn("installed draft: [1]",text)
        self.assertNotIn("def twice", text)
        self.assertEqual(construct.excerpts(a,b,choice,dict(text="x"*6100)),("omitted",""))

    def test_do_not_strip_lines_from_string_literals(self):
        choice = dict(target="twice",held_only=[1],other_only=[2])
        for literal in ('"""a\n# data\n\nb"""', "'''a\n# data\n\nb'''", "'a\\\n# data'"):
            body = "def twice(xs):\n    return "+literal+"\n"
            draft = dict(units={"twice":body})
            kind,text = construct.excerpts(draft,draft,choice,dict(text="order"))
            self.assertEqual(kind,"both")
            self.assertEqual(text.count(body),2)

    def test_callee_change_disqualifies_a_donor(self):
        first = ("def size(xs): return len(xs)\ndef part_1(xs): return 4\n"
                 "def part_2(xs): return part_1(xs)\ndef twice(xs): return part_2(xs)")
        d,_ = self.produce("baseevidencea",[first,"    return part_2(xs)-2",
                           "    return part_2(xs)*size(xs)//2"], ORDER)
        a,b,_ = d["attempts"]
        self.assertEqual(construct.next_subject(a,[a,b],set())["reason"],"complement")
        other = deepcopy(b)
        other["units"]["part_1"] = "def part_1(xs): return 0\n"
        self.assertIsNone(construct.next_subject(a,[a,other],set()))
        # An unobserved result is neither a failed example nor a new gain.
        for row in b["trace"]["conditions"]:
            if row["name"]=="twice" and row["result"]!="passed":
                row["result"] = "unobserved"
        self.assertIsNone(construct.next_subject(a,[a,b],set()))

    def test_try_an_independent_root_after_no_gain(self):
        first = "def size(xs): return 0\ndef twice(xs): return 0"
        for style in STYLES:
            d,s = self.produce("base"+style+"a",[first,"    return -1",
                               "    return 2*len(xs)","    return len(xs)"])
            self.assertEqual((s["calls"],s["status"]),(4,"Review"))
            row, = events(d,"subject")
            self.assertEqual((row["reason"],row["ordinary"],row["target"],row["shown"]),
                             ("untried","size","twice","none"))
            self.assertIn("replacement function def twice(xs)", self.messages[2])
            a,b = d["attempts"][:2]
            for name in ("size","twice"):
                unknown = deepcopy(b)
                for r in unknown["trace"]["conditions"]:
                    if r["name"]==name:
                        r["result"] = "unobserved"
                self.assertIsNone(construct.next_subject(unknown,[a,unknown],set()))
            linked = deepcopy(b)
            linked["trace"]["calls"]["twice"]["uses"] = ["size"]
            self.assertIsNone(construct.next_subject(linked,[a,linked],set()))

    def test_no_intervention_on_initial_or_local_success(self):
        for style in STYLES:
            arm = "base"+style+"a"
            self.assertEqual(runtime.allocation(arm),runtime.allocation("baseunita"))
            for replies in ([lab.GOOD],[lab.BAD,FIX]):
                d,s = self.produce(arm,replies)
                self.assertEqual((s["status"],s["calls"]),("Review",len(replies)))
                self.assertFalse(events(d,"subject"))

    def test_e224_replay_preserves_both_local_opportunities(self):
        for block in "ab":
            order,data,calls = receipts(ROOT/"records/e224","baseunit"+block,"q1")
            for style in STYLES:
                tape = [dict(event="Inference",details=c) for c in calls]
                result = assemble(order,"base"+style+block,tape)
                self.assertEqual(result["product"],version(data["current"]))
                self.assertNotIn("subject",result["workflow"])

    def test_e226_both_target_definitions_fit(self):
        for block,n in (("a",3),("b",4)):
            order,data,calls = receipts(ROOT/"records/e226","baseunit"+block,"q1")
            # These are historical states, not claims about reaching each one.
            history = data["attempts"][:n]
            live = history[history[-1]["selected"]-1]
            choice = construct.next_subject(live,history,set())
            self.assertEqual((choice["reason"],choice["target"]),("complement","cut_mm"))
            other = history[choice["source"]-1]
            msg = branching.instructions(order,plan=dict(route="local",target=choice["target"]))
            shown,packet = construct.excerpts(live,other,choice,msg)
            self.assertEqual(shown,"both")
            for draft in (live,other):
                body = draft["units"]["cut_mm"]
                lines = [s for s in body.splitlines() if s.strip() and not s.lstrip().startswith("#")]
                self.assertIn("\n".join(lines),packet)
            if block=="a":
                # The first three calls are common. Stub the two remaining slots
                # simply to collect the actual fourth request at this boundary.
                replies = [c["response"]["text"] for c in calls[:3]]+["    return []","bad"]
                self.produce("baseevidencea",replies,order)
                self.assertIn(packet,self.messages[3])
