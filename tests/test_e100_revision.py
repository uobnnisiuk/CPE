"""Use scripted model responses but real measurements, guard, lineage and QA."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from cpe.generative.llama import Local, approved
from cpe.plant import Guard, Halt, Ledger, Plant, decode, encode, read, save_new, version
from cpe.studio import revision, runtime
from cpe.studio.lineage import Lineage


class DesignRevision(unittest.TestCase):
    order = dict(kind="argument", request="Find the number of seats.",
                 files={"note.md": "There are two rows of three seats each."})
    first = "ALPHA proposes adding the two counts because each row and each column supplies one seat, giving five."
    second = "BETA counts the seats in both rows, three in each of two rows, so there are six seats."
    question = dict(route="test", target="How many seats in two rows of three?", scope="Same layout.")
    wrong = dict(expression="2+3", basis="GAMMA")
    right = dict(expression="2*3", basis="DELTA")
    model = "    return {'value': 2 * 3, 'MARKER': 2}"
    replace = dict(route="replace", diagnosis="Check dimensions.", design="Count each row.",
                   outstanding="Check applicability.")

    def produce(self, replies, mode="rederive"):
        responses = iter(replies)
        model = SimpleNamespace(profile=Local(runtime.installation(mode)).profile,
                                count=lambda msg, timeout: 100)
        def generate(msg, limit, seed, timeout):
            text = next(responses)
            return dict(text=text if isinstance(text, str) else json.dumps(text), input=100, output=1)
        model.generate = generate
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            save_new(root/"input.json", encode(self.order))
            db = Ledger(Plant(root), "job")
            cell = runtime.Studio(Guard(db, runtime.Sources(root)), model, mode)
            stats = runtime.execute(cell, self.order)
            self.assertIsNone(next(responses, None))
            self.assertEqual(decode(read(db.path/"g1.json"))["order"], self.order)
            self.assertFalse(set(db.objects) & {"gate","permit"})
            material = decode(read(db.path/"g3.json"))["material"]
            graph = Lineage(**material["trial_graph"])
            graph.check()
            events = [decode(line) for line in read(db.path/"events.jsonl").splitlines()]
            prompts = {}
            for event in events:
                if event["event"] == "Inference":
                    data = event["details"]
                    prompts.setdefault(data["node"], []).append(data["message"]["text"])
            return stats, material, prompts, graph

    def test_same_case_constrains_new_design_but_does_not_authorize_release(self):
        stats, data, prompts, graph = self.produce([
            self.first, self.question, self.model, self.wrong, self.replace, self.second, self.right,
            dict(choice="new", reason="Counts both rows.")])
        self.assertEqual((stats["status"], stats["calls"], stats["tools"]), ("Review", 8, 6))
        self.assertEqual(data["current"], self.second+"\n")
        self.assertNotIn("ALPHA", prompts["model"][0])
        self.assertNotIn("ALPHA", prompts["produce"][0])
        self.assertIn("MARKER", prompts["produce"][0])
        for msg in prompts["forecast"]:
            self.assertNotIn("MARKER", msg)
            self.assertNotIn("GAMMA", msg)
        self.assertIn("GAMMA", prompts["retain"][0])
        self.assertIn("DELTA", prompts["retain"][0])
        projections = [r["value"] for r in graph.nodes.values() if r["kind"]=="projection"]
        by_product = {p["product"]: p for p in projections}
        old, new = [by_product[version(data[k])] for k in ("first","current")]
        self.assertEqual(old["case"], new["case"])
        self.assertFalse(old["comparison"]["equal"])
        self.assertTrue(new["comparison"]["equal"])
        graph.withdraw(next(k for k,n in graph.nodes.items() if n["kind"]=="experiment"), "bad input")
        graph.get(data["attempts"][0]["candidate"])
        with self.assertRaises(Halt):
            graph.get(data["attempts"][1]["candidate"])

    def test_remeasure_rebinds_but_does_not_rewrite_prediction(self):
        stats, data, prompts, graph = self.produce([
            self.first, self.question, self.model, self.wrong, dict(self.replace, route="remeasure"),
            "    return {'value': 2 + 3}", dict(self.replace, route="keep")])
        self.assertEqual(len(prompts["forecast"]), 1)
        self.assertEqual(len(prompts["model"]), 2)
        self.assertNotIn("produce", prompts)
        rows = [r["value"] for r in graph.nodes.values() if r["kind"]=="projection"]
        self.assertEqual(len({p["case"] for p in rows}), 2)
        self.assertEqual({p["comparison"]["equal"] for p in rows}, {False, True})
        self.assertTrue(all(p["forecast"]==self.wrong for p in rows))
        self.assertEqual(data["current"], data["first"])
        self.assertEqual(stats["status"], "Review")

    def test_bad_replacement_does_not_erase_retained_draft(self):
        stats, data, prompts, _ = self.produce([
            self.first, dict(self.question, route="rethink"), dict(self.replace, route="revise"), "Short"])
        self.assertEqual([row["selected"] for row in data["attempts"]], [1, 1])
        self.assertNotIn("model", prompts)
        self.assertIn("ALPHA", prompts["produce"][0])
        self.assertEqual(stats["status"], "Review")

    def test_independent_screen_can_block_model_choice(self):
        stats, _, _, _ = self.produce([
            self.first + " https://invalid.example", dict(self.question, route="rethink"),
            dict(self.replace, route="keep")])
        self.assertEqual(stats["status"], "Blocked")

    def test_unavailable_or_unbound_is_not_a_counterexample(self):
        for value in [True, 5.5, "6", 10**18, {}, [6]]:
            self.assertIsNone(revision.measured([dict(report=dict(status="observed", result=value))]))
        with self.assertRaises(Halt):
            revision.experiment(self.order, "case", lambda *a:self.model, lambda *a:dict(source="bad"), None)
        _, _, prompts, graph = self.produce([
            self.first, self.question, "    import os", "    return 1/0", self.wrong,
            dict(self.replace, route="keep")])
        self.assertEqual(len(prompts["model"]), 2)
        row = next(r["value"] for r in graph.nodes.values() if r["kind"]=="projection")
        self.assertEqual(row["comparison"], {"status":"unavailable"})

    def test_control_is_bounded_and_uses_same_equipment(self):
        self.assertEqual(runtime.allocation("roam"), runtime.allocation("rederive"))
        self.assertEqual(runtime.installation("roam"), runtime.installation("rederive"))
        new = approved(Local(runtime.installation("roam")).profile)
        old = approved(Local(runtime.installation("ladder")).profile)
        self.assertEqual((old["context"],new["context"]), (4096,8192))
        self.assertEqual(new["model_sha256"],old["model_sha256"])
        with self.assertRaises(Halt):
            approved(dict(old, context=8192))
        stats, data, _, _ = self.produce([self.first]+[dict(action="compare",instruction="2+3=6")]*6,
                                           "roam")
        self.assertEqual((stats["calls"], stats["tools"]), (7, 8))
        self.assertEqual(len(data["attempts"]), 1)


class GroundedTests(unittest.TestCase):
    def test_adapter_never_whitelists_other_top_level_code(self):
        code = "    return {'value':2*3}\n"
        for call, expected in (("trial()\n",True),("trial(xs)",False),
                               ("    trial()",False),("trial()\nprint(4)",False)):
            program,adapted = revision.adapt(code+call)
            self.assertEqual(adapted,expected)
            self.assertEqual(program.strip().endswith("2*3}"),expected)

    def test_reopen_on_disagreement(self):
        s = DesignRevision()
        results = [s.first, s.question, s.model+"\ntrial()", s.wrong, s.first, s.wrong,
                   {"choice":"old","reason":"provisional"}, s.replace, s.second,
                   s.right, {"choice":"new","reason":"updated"}]
        stats, material, prompts, graph = s.produce(results, mode="grounded")
        self.assertEqual(stats["status"],"Review")
        self.assertEqual(material["current"].strip(),s.second)
        self.assertNotIn("ALPHA",prompts["aim"][0]+prompts["instrument"][0]+prompts["produce"][0])
        self.assertNotIn("MARKER",prompts["forecast"][0])
        projections = [r["value"] for r in graph.nodes.values() if r["kind"]=="projection"]
        self.assertEqual(len({x["case"] for x in projections}),1)
        self.assertEqual(sum(revision.mismatch(x) for x in projections),2)
        self.assertEqual(len(material["attempts"]),3)

    def test_no_measurement_from_failed_code(self):
        runs = [dict(report=dict(status="unavailable",result=99),program="BAD")]
        shown = revision.available(dict(target="test",scope="full",runs=runs))
        self.assertIsNone(shown["value"])
        self.assertFalse(shown["runs"])

    def test_required_instrument_is_only_a_working_measurement(self):
        s = DesignRevision()
        for answer in [s.question, dict(s.question, route="rethink")]:
            replies = [s.first, answer, s.model, s.wrong, s.second, s.right,
                       {"choice":"new", "reason":"reconsidered"}]
            stats, material, prompts, graph = s.produce(replies, mode="measure")
            self.assertEqual(stats["status"], "Review")
            self.assertEqual(runtime.allocation("measure"), runtime.allocation("grounded"))
            self.assertNotIn("ALPHA", prompts["instrument"][0])
            self.assertEqual(material["current"].strip(), s.second)
            self.assertEqual(len(prompts["instrument"]), 1)

    def test_optional_measurement_can_be_skipped(self):
        s = DesignRevision()
        replies = [s.first, dict(s.question, route="rethink"), s.second,
                   {"choice":"old", "reason":"read again"}]
        stats, material, prompts, graph = s.produce(replies, mode="grounded")
        self.assertNotIn("instrument", prompts)
        self.assertEqual(material["current"], material["first"])
