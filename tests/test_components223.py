import unittest
from pathlib import Path
import test_e107 as lab
from test_construct import events
from cpe.plant import decode, read
from cpe.studio import components, experience, runtime
from cpe.studio.comparison import COMPONENTS


class IndependentUnit(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_unchanged_initial_baseline(self):
        for style in set(COMPONENTS)-{"leadprep"}:
            arm = "base"+style+"a"
            data,m = self.produce(arm,[lab.GOOD])
            self.assertEqual(m["calls"],1)
            self.assertEqual(runtime.allocation(arm),runtime.allocation("baseunita"))
            self.assertFalse(events(data,"piece-spec"))
            self.assertFalse(events(data,"preparation"))

    def test_blind_when_no_executable(self):
        for style in set(COMPONENTS)-{"leadprep"}:
            data,m = self.produce("base"+style+"a",["bad","    return len(xs)","    return 2*len(xs)"])
            self.assertEqual((m["status"],m["calls"]),("Review",3))
            self.assertEqual(len(events(data,"piece-use")),1)
            self.assertTrue(events(data,"piece-use")[0]["installed"])
            self.assertEqual([experience.VERIFY["advice"] in msg for msg in self.messages],
                             [False]+[style.endswith("prep")]*2)
            for msg in self.messages[1:]:
                self.assertEqual("executable reference" in msg,style.startswith("oracle"))
                self.assertNotIn('"tests"',msg)
                self.assertNotIn("bad",msg)

    def test_trim_first(self):
        data,m = self.produce("baseoracleprepa",[lab.GOOD+"\ndef part_1(xs): return 1"])
        self.assertEqual((m["status"],m["calls"]),("Review",1))
        self.assertEqual(data["attempts"][1]["plan"]["route"],"trim")
        self.assertFalse(events(data,"piece-result"))

    def test_reuse_passed_code(self):
        data,m = self.produce("basepartprepb",[lab.BAD,"    return 2*len(xs)"])
        self.assertEqual((m["status"],m["calls"]),("Review",2))
        self.assertEqual(data["attempts"][0]["sources"]["size"],data["attempts"][1]["sources"]["size"])
        self.assertEqual(events(data,"piece-result")[0]["target"],"twice")

    def test_reject_extra_unit(self):
        data,m = self.produce("baseoraclea",[lab.BAD,"    return 2*len(xs)\ndef size(xs): return 999",
                              "    return 2*size(xs)"])
        self.assertEqual(m["status"],"Review")
        self.assertIn("def size(xs): return len(xs)",data["current"])
        self.assertNotIn("999",data["current"])

    def test_no_reference_as_grade(self):
        data,m = self.produce("baseoracleprepa",["bad","    return len(xs)",
                         "    return 0", "    return 2*size(xs)"])
        self.assertEqual(m["status"],"Review")
        self.assertEqual(m["calls"],4)
        self.assertNotIn(experience.VERIFY["advice"],self.messages[-1])
        self.assertIn("contradiction",{v["outcome"] for v in events(data,"piece-result")})
        self.assertEqual(data["attempts"][1]["trace"]["passed"],[1])
        self.assertEqual(data["attempts"][2]["trace"]["passed"],[1,2])

    def test_unavailable_body_does_not_strand_other(self):
        data,m = self.produce("baseparta",["bad","    return len(xs)","    return (",
                                               "    return 2*size(xs)"])
        self.assertEqual(m["status"],"Review")
        self.assertEqual(len(events(data,"piece-repair")),1)

    def test_known_blind_result_and_frozen_e222_assembly(self):
        root = Path(__file__).resolve().parents[1]
        o = decode(read(root/"examples/e222/q1.json"))
        a,b = [x["name"] for x in o["api"]]
        source = decode(read(root/"records/e222/early.json"))["models"][a]["base72B"]["spec"]
        oracle = decode(read(root/"records/e222/partition.json"))
        self.assertEqual(components.consumer(o,a,b)[0],oracle["solutions"])
        d,m = self.produce("baseoracleprepa",["bad",source.split("\n",1)[1]],o)
        self.assertEqual((m["status"],m["calls"]),("Review",2))
        self.assertEqual(d["current"].strip(),oracle["products"][0]["implementation"].strip())
        self.assertEqual(len(events(d,"composition")),1)

    def test_contract_recovery_with_boundaries_and_retry_limit(self):
        d,m = self.produce("basepartprepa",["bad","    return 0","    return 0","bad","bad"])
        self.assertEqual((m["status"],m["calls"]),("Blocked",5))
        self.assertLessEqual(m["tools"],21)
        self.assertTrue(d["attempts"][1]["units"])
        self.assertEqual(d["attempts"][-1]["selected"],2)

    def test_without_any_product_or_when_first_is_empty(self):
        for style,opening in (("leadprep",[]),("oracle",[""])):
            data,m = self.produce("base"+style+"b",opening+["    return len(xs)","    return 2*len(xs)"])
            self.assertEqual((len(data["attempts"]),m["status"]),(1,"Review"))
            self.assertEqual(m["calls"],len(opening)+2)

    def test_no_tie_for_whole_rewrite_of_completed_public_api(self):
        data,m = self.produce("baseparta",[lab.BAD,"    return 0","    return 0",
                              "    return 0","def size(xs): return 2\ndef twice(xs): return 0"])
        self.assertEqual(m["calls"],5)
        self.assertIn("def size(xs): return len(xs)",data["current"])
        self.assertNotIn("def size(xs): return 2",data["current"])

    def test_strip_obsolete_helper_on_partial_replacement(self):
        old = lab.BAD.replace("1*size(xs)","part_1(xs)")+"\ndef part_1(xs): return 0"
        data,m = self.produce("baseoraclea",[old,"    return 2*len(xs)"])
        self.assertEqual((m["calls"],m["status"]),(2,"Review"))
        self.assertEqual(events(data,"piece-use")[0]["proposal"],3)
        self.assertEqual(data["attempts"][0]["sources"]["size"],data["attempts"][-1]["sources"]["size"])
