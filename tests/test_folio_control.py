"""Two-graph trials with real QA and release. Only the inference endpoint is simulated."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from cpe.folio import allocation, control
from cpe.generative.llama import Local
from cpe.plant import Halt, Plant, audit, decode, digest, encode, read, version


class Reader:
    profile = Local("q40").profile

    def __init__(self, answer):
        self.answer = answer
        self.calls = 0

    def count(self, message, timeout):
        return 100

    def generate(self, message, limit, seed, timeout):
        self.calls += 1
        return dict(text=encode(self.answer).decode(), input=100, output=16, seed=seed,
                    prompt=version(Local().prompt(message)))


class FolioControlTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.raw = encode(dict(title="開室案内", request="利用案内を原文から引用してください。",
                               sections=[dict(heading="開始", question="開室時刻は？"),
                                         dict(heading="終了", question="閉室時刻は？")],
                               sources=[dict(id="s1", origin="掲示", text="9時から17時まで開室します。"),
                                        dict(id="s2", origin="手引き", text="開室は9時です。"),
                                        dict(id="s3", origin="提案", text="延長を検討します。")]))
        self.job = self.root/"runs/job"

    def prepare(self, mode="reader", **picks):
        self.reader = Reader(picks or dict(q1="s2", q2="s1"))
        self.panel = control.prepare(self.root, self.raw, self.reader, principal="alice",
                                     ticket="sample", mode=mode)
        self.seal = self.panel["seal"]

    def finish(self, receipt):
        approval = version(receipt)
        summary = control.finish(self.root, self.raw, self.seal, receipt, approval)
        self.assertEqual(control.verify(self.root, self.raw, self.seal, approval), summary)
        self.assertEqual(self.reader.calls, 1)
        self.assertEqual((summary["calls"], summary["input_tokens"], summary["output_tokens"]), (1, 100, 16))
        return summary["status"]

    def test_joint_allocation_and_release(self):
        self.prepare("contrast", q1="s1", alt_q1="s2", q2="s1", alt_q2="none")
        self.assertEqual(self.panel["offers"], [["s1", "s2"], ["s1"]])
        self.assertNotIn("permit.json", audit(self.root/"runs/prepare"))
        self.assertFalse(self.job.exists())
        receipt = allocation.decide(self.panel, "reviewer", [[True, True], [True]])
        self.assertEqual(receipt["chosen"], ["s2", "s1"])
        self.assertEqual(self.finish(receipt), "Delivered")
        manifest = audit(self.job)
        self.assertEqual(manifest["delivery.zip"], manifest["candidate.zip"])
        self.assertEqual(decode(read(self.job/"permit.json"))["package"], manifest["delivery.zip"])
        with ZipFile(self.job/"delivery.zip") as product:
            self.assertEqual([r["id"] for r in decode(product.read("evidence.json"))], ["s2", "s1"])
        with self.assertRaises(Halt):
            control.finish(self.root, self.raw, self.seal, receipt, version(receipt))

    def test_no_complete_distinct_assignment(self):
        self.prepare(q1="s1", q2="s1")
        receipt = allocation.decide(self.panel, "reviewer", [[True], [True]])
        self.assertIsNone(receipt["chosen"])
        self.assertEqual(self.finish(receipt), "Blocked")
        self.assertTrue({"g3.json", "gate.json", "permit.json", "delivery.zip"}.isdisjoint(audit(self.job)))

    def test_principal_cannot_approve_or_supply_an_answer(self):
        self.prepare()
        votes = [[True], [True]]
        with self.assertRaises(Halt):
            allocation.decide(self.panel, "alice", votes)
        with self.assertRaises(Halt):
            allocation.decide(self.panel, "reviewer", [[True], [1]])
        receipt = allocation.decide(self.panel, "reviewer", votes)
        for forged in (dict(receipt, reviewer="alice"), dict(receipt, chosen=["s3", "s1"]),
                       dict(receipt, seal="f"*64)):
            with self.assertRaises(Halt):
                control.finish(self.root, self.raw, self.seal, forged, version(forged))
        with self.assertRaises(Halt):
            control.finish(self.root, self.raw, self.seal, dict(receipt, reviewer="other"), version(receipt))
        self.assertFalse(self.job.exists())

    def test_stop_and_changed_checkpoint_prevent_resume(self):
        self.prepare()
        receipt = allocation.decide(self.panel, "reviewer", [[True], [True]])
        plant = Plant(self.root)
        plant.stop()
        with self.assertRaises(Halt):
            control.finish(self.root, self.raw, self.seal, receipt, version(receipt))
        plant.resume()
        with self.assertRaises(Halt):
            control.panel(self.root, self.raw+b" ", self.seal)
        (plant.lookup("prepare")/"g3.json").write_bytes(b"{}")
        with self.assertRaises(Halt):
            control.finish(self.root, self.raw, self.seal, receipt, version(receipt))
        self.assertFalse(self.job.exists())

    def test_resealed_evidence_disagrees_with_replay(self):
        self.prepare("paired")
        flags = [[i == choice for i in row] for row, choice in zip(self.panel["offers"], ("s2", "s1"))]
        receipt = allocation.decide(self.panel, "reviewer", flags)
        self.assertEqual(self.finish(receipt), "Delivered")
        manifest = audit(self.job)
        path = self.job/"permit.json"
        path.write_bytes(encode(dict(package="f"*64)))
        manifest[path.name] = digest(read(path))
        (self.job/"manifest.json").write_bytes(encode(manifest))
        with self.assertRaises(Halt):
            control.verify(self.root, self.raw, self.seal, version(receipt))
