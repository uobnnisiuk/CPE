"""Adversarial evidence orders. Only the inference endpoint is simulated."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cpe.evidence import planning, runtime
from cpe.generative.llama import Local
from cpe.generative.witness import Transcript
from cpe.plant import Halt, Plant, audit, decode, digest, encode, read, version


class Reader:
    def __init__(self):
        self.profile = Local("q40").profile
        self.messages = []
        self.answer = dict(q1="s1", q2="s2")
        self.fail_first = False

    def count(self, message, timeout):
        return 100

    def generate(self, message, limit, seed, timeout):
        self.messages.append(message)
        if self.fail_first and len(self.messages) == 1:
            raise TimeoutError
        return dict(text=encode(self.answer).decode(), input=100, output=12, seed=seed,
                    prompt=version(Local().prompt(message)))


class EvidenceRuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.plant = Plant(root/"plant")
        self.reader = Reader()
        self.order = root/"order.json"
        self.order.write_bytes(encode(dict(
            request="会場案内を原文と出典付きで作ってください。", title="行事のお知らせ",
            sections=[dict(heading="受付", question="受付はどこですか。"),
                      dict(heading="記念品", question="記念品は何ですか。")],
            sources=[dict(id="s1", origin="会場", text="受付は中庭です。"),
                     dict(id="s2", origin="準備", text="記念品はしおりです。"),
                     dict(id="s3", origin="提案", text="玄関案は取り下げました。")])))
        self.review = root/"review.json"
        self.review.write_bytes(encode(dict(trial=[["s1"], ["s2"]])))
        approval = dict(pin=digest(read(self.review)), key="trial", order=digest(read(self.order)))
        self.options = dict(mode="reader", review_file=self.review, review_pin=approval["pin"],
                            review_key="trial", expected_order=approval["order"],
                            expected_review=version(approval))

    def submit(self, name="trial", **changes):
        row = runtime.submit(self.plant, name, self.order, self.reader, **(self.options | changes))
        self.path = self.plant.lookup(name)
        manifest = audit(self.path)
        self.assertEqual(row, self.get("summary"))
        if row["status"] != "Delivered":
            self.assertNotIn("permit.json", manifest)
            self.assertNotIn("delivery.zip", manifest)
        return row

    def get(self, key):
        return decode(read(self.path/(key+".json")))

    def events(self):
        return [decode(line) for line in read(self.path/"events.jsonl").splitlines()]

    def test_approval_binds_order_review_and_key_before_work(self):
        for n, change in enumerate((dict(expected_review="0"*64), dict(review_key="other"),
                                    dict(review_pin="0"*64), dict(expected_order="0"*64))):
            with self.subTest(change=change):
                row = self.submit("bad"+str(n), **change)
                self.assertEqual((row["status"], row["charges"]), ("Blocked", 0))
                self.assertFalse((self.path/"g1.json").exists())
        self.assertFalse(self.reader.messages)

    def test_stop_and_exhaustion_cannot_release(self):
        self.plant.stop()
        row = self.submit("stopped")
        self.assertEqual((row["reason"], row["charges"]), ("GOV stop", 0))
        self.plant.resume()
        with patch.object(self.reader, "count", return_value=4096):
            row = self.submit("over")
        self.assertEqual((row["status"], row["reason"]), ("Exhausted", "token budget"))
        self.assertFalse(self.reader.messages)

    def test_designer_cannot_discard_gate(self):
        def bypass(*args):
            plan = planning.definition(*args)
            plan["steps"]["qa"]["deps"].clear()
            return plan

        with patch.object(planning, "design", bypass):
            row = self.submit()
        self.assertEqual((row["reason"], row["calls"]), ("unapproved graph", 0))
        self.assertFalse((self.path/"g2.json").exists())

    def test_reader_cannot_extend_contract_or_override_qa(self):
        self.reader.answer.update(verdict="Pass")
        self.assertEqual(self.submit()["status"], "Blocked")
        self.assertFalse((self.path/"g3.json").exists())

    def test_rejected_selection_points_to_read_not_child_generation(self):
        self.reader.answer["q2"] = "s1"
        self.assertEqual(self.submit()["status"], "Exhausted")
        rejected, = [e["details"] for e in self.events() if e["event"] == "Rejected"]
        outer, = [e["details"]["call"] for e in self.events()
                  if e["event"] == "read" and e["channel"] == "resource"]
        self.assertEqual((rejected["node"], rejected["call"]), ("consult", outer))

    def test_semantic_failure_and_stale_review_are_terminal(self):
        self.reader.answer["q1"] = "s3"
        for name, verdict in (("wrong", "Fail"), ("changed", "Inconclusive")):
            with self.subTest(name=name):
                row = self.submit(name)
                self.assertEqual((row["status"], row["reason"]), ("Blocked", "QA denied"))
                proof = self.get("evidence")
                self.assertEqual(proof["result"]["verdict"], "Pass")
                self.assertEqual(proof["properties"]["verdict"], verdict)
                self.assertFalse((self.path/"gate.json").exists())
                self.assertEqual(row["calls"], 1)
            if name == "wrong":
                self.review.write_bytes(encode(dict(trial=[["s3"], ["s2"]])))

    def test_tampering_after_qa_prevents_authorization(self):
        inspect = runtime.inspect

        def swap(db, *args):
            approved = inspect(db, *args)
            (db.path/"candidate.zip").write_bytes(b"replacement")
            return approved

        with patch.object(runtime, "inspect", swap):
            row = self.submit(mode="index")
        self.assertEqual(row["reason"], "changed submission")
        self.assertTrue((self.path/"gate.json").exists())
        self.assertFalse(self.reader.messages)

    def test_recovery_keeps_parent_call_and_replay_rechecks_qa(self):
        self.reader.fail_first = True
        row = self.submit()
        self.assertEqual((row["status"], row["calls"], row["recoveries"]), ("Delivered", 2, 1))
        self.assertEqual((row["input_tokens"], row["output_tokens"]), (200, 144+12))
        events = self.events()
        charges = {e["details"]["call"]: e["event"] for e in events if e["channel"] == "resource"}
        self.assertEqual(len(charges), row["charges"])
        outer = self.get("g3")["lineage"]["consult"]["call"]
        self.assertEqual(charges[outer], "read")
        accepted, = [e["details"] for e in events if e["event"] == "StageAccepted"
                     and e["details"]["node"] == "consult"]
        self.assertEqual(accepted["call"], outer)
        children = [e["details"] for e in events if e["event"] == "Inference"]
        self.assertEqual([r["state"] for r in children], ["fault", "ok"])
        for child in children:
            self.assertEqual(charges[child["call"]], "generate")
            self.assertNotIn(self.options["review_pin"], child["message"]["text"])
            self.assertNotIn(str(self.review), child["message"]["text"])
        original = read(self.path/"delivery.zip")
        self.assertEqual(self.get("permit")["package"], digest(original))
        self.reader = Transcript(self.reader.profile, events)
        self.assertEqual(self.submit("replay")["status"], "Delivered")
        self.assertFalse(self.reader.rows)
        self.assertEqual(original, read(self.path/"delivery.zip"))
        with self.assertRaisesRegex(Halt, "duplicate order"):
            self.submit("replay")
        (self.path/"delivery.zip").write_bytes(b"changed")
        with self.assertRaisesRegex(Halt, "mismatch delivery"):
            audit(self.path)
        self.reader = Transcript(self.reader.profile, events)
        self.review.write_bytes(encode(dict(trial=[["s3"], ["s2"]])))
        self.assertEqual(self.submit("stale")["reason"], "QA denied")
        self.assertFalse(self.reader.rows)
