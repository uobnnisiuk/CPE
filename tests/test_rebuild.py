"""Scripted isolation checks only. Real exposure is measured on each recorded order."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cpe.generative.llama import Local
from cpe.plant import Guard, Ledger, Plant, decode, encode, read, version
from cpe.studio import handoff, runtime, session

ORDER = dict(kind="argument", request="Explain these values.", files={"a.md":"Compare one with two."})
ANSWER = "The benchmark is one unit smaller. A mark of two is higher than a mark of one."


class Rebuild(TestCase):
    def test_preserve_contract(self):
        source = "def current(x): return x"
        order = dict(kind="maintenance", request="Preserve blanks.",
                     files={"module.py":source, "contract.md":"Strings only."},
                     examples=[dict(args=[["a"]], expected=["a"])])
        message = handoff.rebuild(order, session.brief, "Read the sample")
        self.assertEqual(message["format"], "python")
        for fragment in [source, order["request"], "Strings only.", "Read the sample", '"expected":["a"]']:
            self.assertIn(fragment, message["text"])
        self.assertEqual(runtime.allocation("rebuild"), runtime.allocation("prospective"))

    def produce(self, mode, decision):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            plant = Plant(root)
            (root/"input.json").write_bytes(encode(ORDER))
            pins = runtime.Sources(root)
            db = Ledger(plant, "job")
            model = Local("q40")
            terms = iter([json.dumps(dict(op="draft", intent="explain", prediction="", input="")),
                          ANSWER, json.dumps(dict(source="a.md", risk="difference", left="2-1",
                                                  right="1", prediction="unseen prediction")),
                          json.dumps(dict(coverage="unverified suggestion", action=decision,
                                          instruction="Clarify the unit.")), "bad"])
            prompts = []

            def generate(message, limit, seed, timeout):
                prompts.append(message)
                return dict(text=next(terms), input=100, output=20, seed=seed, limit=False,
                            prompt=version(model.prompt(message)))

            with patch.object(model, "count", return_value=100), patch.object(model, "generate", generate):
                stats = runtime.execute(runtime.Studio(Guard(db, pins), model, mode), ORDER)
            db.seal()
            self.assertEqual(stats, runtime.replay_at(db.path, pins, ORDER, mode))
            self.assertEqual(stats["status"], "Review")
            self.assertFalse((db.path/"permit.json").exists())
            return prompts, decode(read(db.path/"g3.json"))["material"]

    def test_only_patch_writer_changes(self):
        for decision in ("KEEP", "RETHINK", "PATCH"):
            first, baseline = self.produce("prospective", decision)
            second, alternative = self.produce("rebuild", decision)
            self.assertEqual(first[:4], second[:4])
            self.assertEqual(baseline["challenge"], alternative["challenge"])
            if decision != "PATCH":
                self.assertEqual(first, second)
                continue
            self.assertEqual(len(second), 5)
            self.assertIn(ANSWER, first[-1]["text"])
            self.assertNotIn(ANSWER, second[-1]["text"])
            self.assertIn("Clarify the unit.", second[-1]["text"])
            self.assertIn(ORDER["files"]["a.md"], second[-1]["text"])
            self.assertEqual(alternative["terminal"], "restore after regression")
            self.assertEqual(alternative["first"], alternative["current"])
