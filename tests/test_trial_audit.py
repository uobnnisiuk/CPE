"""Negative controls on the retained experiment. No GGUF or private inputs."""
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest

from audit_e4 import audit


class TrialAudit(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = copytree("records/e4/main", Path(tmp.name)/"trial")

    def test_retained(self):
        self.assertEqual(audit(self.base), json.loads((self.base/"summary.json").read_bytes()))

    def test_lost_order(self):
        path = self.base/"timing.jsonl"
        path.write_bytes(b"".join(path.read_bytes().splitlines(keepends=True)[1:]))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            audit(self.base)

    def test_edited_score(self):
        path = self.base/"scores.json"
        scores = json.loads(path.read_bytes())
        scores["b-alpha-71"]["false_accept"] = True
        path.write_text(json.dumps(scores))
        with self.assertRaisesRegex(ValueError, "outcome"):
            audit(self.base)

    def test_tampered_product(self):
        (self.base/"products/b-alpha-71.zip").write_bytes(b"edited")
        with self.assertRaisesRegex(ValueError, "exported"):
            audit(self.base)

    def test_mismatched_budget(self):
        path = self.base/"settings.json"
        settings = json.loads(path.read_bytes())
        settings["limits"]["calls"] += 1
        path.write_text(json.dumps(settings))
        with self.assertRaisesRegex(ValueError, "protocol"):
            audit(self.base)
