"""A learned risk signal must never become an approval."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cpe.folio import control, reread, allocation
from cpe.generative.llama import Local
from cpe.plant import Halt, decode, encode, read, version
from cpe.reconsider import learn, locate


class SecondRead(TestCase):
    def test_grouped_guard_and_abstention(self):
        trials = [(i, i < 4, ["old"] if i < 4 else []) for i in range(8)]
        self.assertEqual(learn(trials, "x")["guards"], ["old"])
        self.assertFalse(learn([(k, f, ["all"]) for k, f, _ in trials], "x")["guards"])
        with self.assertRaises(Halt):
            learn(trials + trials[:1], "x")
        self.assertEqual(locate([("a", []), ("b", []), ("a", [])], []), [0, 2])

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.order = dict(title="開室案内", request="資料で裏付けてください。",
                          sections=[dict(heading="開始", question="開室時刻は？"),
                                    dict(heading="終了", question="閉室時刻は？")],
                          sources=[dict(id="s1", origin="掲示", text="17時まで開室します。"),
                                   dict(id="s2", origin="手引き", text="開室は9時です。"),
                                   dict(id="s3", origin="提案", text="10時からにします。")])
        self.raw = encode(self.order)
        self.model = Local("q40")
        self.model.count = lambda *args: 100
        self.model.generate = self.infer
        self.prompts = []

    def infer(self, message, limit, seed, timeout):
        self.prompts.append(message)
        return dict(text=encode(self.answers.pop(0)).decode(), input=100, output=16, seed=seed,
                    prompt=version(self.model.prompt(message)))

    def start(self, q1, next_pick):
        self.answers = [dict(q1=q1, q2="s1", alt_q1="none", alt_q2="none"), next_pick]
        return control.prepare(self.root, self.raw, self.model, principal="alice",
                               ticket="signed", mode="adaptive")

    def test_stop_at_review_and_replay(self):
        view = self.start("s3", {"q1": "s2"})
        self.assertEqual(view["offers"], [["s2"], ["s1"]])
        self.assertEqual(len(self.prompts), 2)
        self.assertNotIn("掲示", self.prompts[-1]["text"])
        self.assertEqual(list(self.prompts[-1]["schema"]["properties"]), ["q1"])
        trace = decode(read(self.root/"runs/prepare/g3.json"))
        self.assertEqual(trace["reconsider"]["changed"], ["q1"])
        receipt = allocation.decide(view, "reviewer", [[False], [True]])
        summary = control.finish(self.root, self.raw, view["seal"], receipt, version(receipt))
        self.assertEqual((summary["status"], summary["calls"]), ("Blocked", 2))
        self.assertEqual(control.verify(self.root, self.raw, view["seal"], version(receipt)), summary)
        self.assertFalse((self.root/"runs/job/permit.json").exists())

    def test_locked_source(self):
        with self.assertRaises(Halt):
            self.start("s3", {"q1": "s1"})

    def test_no_trigger_and_reject_substitution(self):
        self.start("s2", {})
        self.assertEqual(len(self.prompts), 1)
        with self.assertRaises(Halt):
            reread.route(self.order, {"q1": ["s3"]}, dict(reread.contract(), limit=2))
