"""Exercise independent production and order-local transfers with scripted replies."""
from copy import deepcopy
import unittest
from unittest.mock import patch

import test_e107 as lab
from test_construct import events
from cpe.studio import runtime, salvage, workshop


def module(size, twice):
    return "def size(xs): return "+size+"\ndef twice(xs): return "+twice


LEFT = module("len(xs)", "-1")
RIGHT = module("-1", "2*len(xs)")
NEITHER = module("-1", "-1")
PART = module("-1", "4")
ORDER = deepcopy(lab.ORDER)
for api,expected in zip(ORDER["api"],(1,2)):
    api["tests"].append(dict(args=[[1]],expected=expected))


class CollectedProduction(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_same_budget_and_no_change_to_initial_success(self):
        for suffix in "ab":
            self.produce("basealone"+suffix,[lab.GOOD])
            first = self.messages[0]
            for style in ("collect","resume"):
                mode = "base"+style+suffix
                with self.subTest(mode=mode):
                    self.assertEqual(runtime.allocation(mode),runtime.allocation("basealone"+suffix))
                    d,s = self.produce(mode,[lab.GOOD])
                    self.assertEqual((s["status"],s["calls"],s["tools"]),("Review",1,2))
                    self.assertEqual(self.messages,[first])
                    self.assertEqual(d["first"],d["current"])

    def test_rejected_whole_supplies_one_missing_definition(self):
        for mode in ("basecollecta","baseresumeb"):
            with self.subTest(mode=mode):
                d,s = self.produce(mode,[LEFT,RIGHT])
                a,b,c = d["attempts"]
                self.assertEqual([r["trace"]["passed"] for r in (a,b,c)],[[1],[2],[1,2]])
                self.assertEqual((b["selected"],c["base"],c["selected"]),(1,1,3))
                self.assertEqual((c["plan"]["route"],c["calls"],c["tools"]),("collect",2,3))
                self.assertEqual((s["status"],s["calls"],s["tools"]),("Review",2,4))
                self.assertEqual(self.messages[0],self.messages[1])
                self.assertEqual(c["units"]["size"],a["units"]["size"])
                self.assertEqual(c["units"]["twice"],b["units"]["twice"])
                self.assertEqual(c["screen"]["checked"],2)
                self.assertEqual(c["text"],d["current"])
                proof, = events(d,"collection")
                self.assertEqual((proof["active"],proof["source"],proof["reserved"]),(1,2,3))
                self.assertEqual(proof["edit"]["take"],["twice"])
                self.assertFalse(events(d,"unresolved"))

    def test_skip_conflicting_closures_unobserved_and_common_failures(self):
        conflict = module("len(xs)+1","2*(size(xs)-1)")
        for candidate,hits in ((conflict,[2]),("bad",[]),(NEITHER,[])):
            with self.subTest(candidate=candidate):
                d,s = self.produce("baseresumea",[LEFT,candidate,NEITHER,lab.GOOD])
                self.assertEqual(d["attempts"][1]["trace"]["passed"],hits)
                self.assertEqual([r["plan"]["route"] for r in d["attempts"]],["direct"]*4)
                self.assertEqual(len(set(self.messages)),1)
                self.assertEqual((s["calls"],s["tools"],s["status"]),(4,5,"Review"))

    def test_no_join_inside_one_interface_with_incomparable_cases(self):
        d,s = self.produce("basecollectb",[module("len(xs)","4"),module("len(xs)","2"),
                                           lab.GOOD],ORDER)
        self.assertEqual([r["trace"]["passed"] for r in d["attempts"]],
                         [[1,2,3],[1,2,4],[1,2,3,4]])
        self.assertEqual((s["calls"],s["tools"],s["status"]),(3,4,"Review"))

    def test_screen_rejects_an_unproductive_proposed_transfer(self):
        # Inject a faulty assembly, leaving the inspector and retention decision real.
        original = salvage.joins
        def faulty(*args):
            for edit,_ in original(*args):
                yield edit,module("len(xs)","-2")
        with patch.object(salvage,"joins",faulty):
            d,s = self.produce("baseresumea",[LEFT,RIGHT,NEITHER,lab.GOOD])
        attempted = d["attempts"][2]
        self.assertEqual((attempted["plan"]["route"],attempted["screen"]["checked"]),("collect",2))
        self.assertEqual((attempted["added"],attempted["selected"]),([],1))
        self.assertFalse(events(d,"unresolved"))
        self.assertEqual((s["calls"],s["status"]),(4,"Review"))

    def test_all_independent_slots_preserved_even_after_three_joins(self):
        order = deepcopy(lab.ORDER)
        order["api"][1]["tests"] = [dict(args=[list(range(n))],expected=2*n) for n in range(1,5)]
        donors = [module("-1","2*len(xs) if len(xs)<="+str(i)+" else -1") for i in range(1,4)]
        d,s = self.produce("basecollecta",[LEFT,*donors,lab.GOOD],order)
        drafts = d["attempts"]
        self.assertEqual(len(drafts),workshop.LIMIT)
        self.assertEqual([r["calls"] for r in drafts if r["plan"]["route"]=="collect"],[2,3,4])
        self.assertEqual([r["calls"] for r in drafts if r["plan"]["route"]=="direct"],[1,2,3,4,5])
        self.assertEqual(len(set(self.messages)),1)
        self.assertEqual((s["status"],s["calls"],s["tools"]),("Review",5,workshop.LIMIT+1))
        # A fourth possible join would overflow the eight-version budget.
        d,s = self.produce("basecollectb",[LEFT,*donors,RIGHT],order)
        self.assertEqual(len(d["attempts"]),workshop.LIMIT)
        self.assertEqual((s["status"],s["calls"],len(events(d,"collection"))),("Blocked",5,3))

    def test_last_whole_draft_still_permits_a_charged_transfer(self):
        d,s = self.produce("baseresumeb",[LEFT,NEITHER,NEITHER,NEITHER,RIGHT])
        self.assertEqual(d["attempts"][-1]["plan"]["route"],"collect")
        self.assertEqual((s["status"],s["calls"],s["tools"]),("Review",5,7))
        self.assertEqual(len(set(self.messages)),1)

    def test_resume_only_after_independent_retry_and_only_for_missing_function(self):
        d,s = self.produce("baseresumea",[LEFT,PART,NEITHER,"def twice(xs): return 2*size(xs)"],ORDER)
        a,b,joined,retry,revision = d["attempts"]
        self.assertEqual([r["plan"]["route"] for r in (a,b,joined,retry,revision)],
                         ["direct","direct","collect","direct","resume"])
        self.assertEqual(retry["selected"],joined["number"])
        self.assertEqual(revision["sources"]["size"],joined["sources"]["size"])
        row, = events(d,"unresolved")
        self.assertEqual((row["target"],row["active"],row["cases"]),("twice",3,[4]))
        self.assertEqual(len(set(self.messages[:3])),1)
        self.assertIn("replacement function def twice(xs)",self.messages[3])
        self.assertIn(joined["text"],self.messages[3])
        self.assertEqual((s["status"],s["calls"],s["tools"]),("Review",4,6))

    def test_common_input_across_interfaces_requests_whole_module(self):
        d,s = self.produce("baseresumeb",[module("2","-1"),PART,NEITHER,lab.GOOD],ORDER)
        row, = events(d,"unresolved")
        self.assertEqual((row["target"],row["cases"]),("all",[2,4]))
        self.assertIn("complete Python module",self.messages[3])
        self.assertIn(d["attempts"][2]["text"],self.messages[3])
        self.assertEqual(d["attempts"][-1]["added"],[2,4])
        self.assertEqual((s["status"],s["calls"]),("Review",4))

    def test_resume_is_not_repeated_and_does_not_trade_successes(self):
        for answer in ("def twice(xs): return 2", "def twice(xs): return 4", "bad"):
            with self.subTest(answer=answer):
                d,s = self.produce("baseresumea",[LEFT,PART,NEITHER,answer,lab.GOOD],ORDER)
                revision = d["attempts"][4]
                self.assertEqual((revision["plan"]["route"],revision["selected"]),("resume",3))
                self.assertEqual(len(events(d,"unresolved")),1)
                self.assertEqual(self.messages[4],self.messages[0])
                self.assertEqual((s["status"],s["calls"]),("Review",5))

    def test_skip_resume_after_an_unobserved_trial_or_loss_of_transferred_body(self):
        for third in ("bad", module("len(xs)","4+0")):
            with self.subTest(third=third):
                d,s = self.produce("baseresumeb",[LEFT,PART,third,lab.GOOD],ORDER)
                self.assertEqual(len(events(d,"collection")),1)
                self.assertFalse(events(d,"unresolved"))
                self.assertEqual(len(set(self.messages)),1)
                self.assertEqual((s["status"],s["calls"]),("Review",4))

    def test_never_passed_means_every_observed_version(self):
        # PART passes the missing case but cannot replace the prior joined definition.
        earlier = module("-1","2")
        d,s = self.produce("baseresumea",[LEFT,earlier,PART,NEITHER,lab.GOOD],ORDER)
        self.assertEqual(d["attempts"][2]["trace"]["passed"],[1,2,4])
        self.assertEqual(d["attempts"][3]["trace"]["passed"],[3])
        self.assertEqual(d["attempts"][3]["selected"],3)
        self.assertFalse(events(d,"unresolved"))
        self.assertEqual(len(set(self.messages)),1)
        self.assertEqual((s["status"],s["calls"]),("Review",5))

    def test_never_clip_a_long_working_module_to_force_a_resume(self):
        long = "def size(xs):\n    #"+"x"*5300+"\n    return len(xs)\ndef twice(xs): return -1"
        d,s = self.produce("baseresumea",[long,PART,NEITHER,lab.GOOD],ORDER)
        self.assertGreater(len(d["attempts"][2]["text"]),5300)
        self.assertEqual(len(events(d,"collection")),1)
        self.assertFalse(events(d,"unresolved"))
        self.assertEqual((s["status"],s["calls"]),("Review",4))
