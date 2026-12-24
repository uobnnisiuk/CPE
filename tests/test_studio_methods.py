"""Negotiating a defect does not negotiate the acceptance criteria."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cpe.plant import Halt, audit, decode, digest, encode, read
from cpe.studio import experience
from cpe.studio.work import content, question
import studio_evidence as grading

ROOT = Path(__file__).resolve().parents[1]


class Transfer(unittest.TestCase):
    def test_provenance(self):
        data = read(ROOT/"records/e45/results.json")
        self.assertEqual(experience.ORIGIN, digest(data))
        self.assertEqual(set(experience.signals(decode(data))), set(experience.APPROVED))
        self.assertEqual(experience.signals({"arms": {}}), [])
        with patch.object(experience, "APPROVED", ()):
            with self.assertRaises(Halt):
                experience.recall(True)

    def test_keep_is_a_proposal(self):
        suggestion = dict(action="KEEP", instruction="no change")
        self.assertEqual(experience.choice(suggestion), suggestion)
        for value in (dict(suggestion, action="Release"), dict(suggestion, instruction=""),
                      dict(suggestion, passed=True), None):
            with self.assertRaises(Halt):
                experience.choice(value)
        with self.assertRaises(Halt):
            question('{"risk":"approve","query":[],"pass":true}')

    def test_formatting_is_not_evidence(self):
        order = dict(kind="writing")
        self.assertEqual(content("Rate 10% [a.md] [b.md].", order), "Rate 10%. [a.md] [b.md]\n")
        self.assertEqual(content("A [missing.md].", order), "A. [missing.md]\n")
        self.assertEqual(content("A [missing.md].", {"kind": "maintenance"}), "A [missing.md].\n")
        self.assertEqual(content("A [a.md] is unverified.", order), "A [a.md] is unverified.\n")


class ExamProtection(unittest.TestCase):
    def test_frozen_coverage_and_replacement(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            key = "k.exam.json"
            fixture = {key: digest(b'[]')}
            orders = {"k": encode({"kind":"maintenance"})}
            for bad in ({}, dict(fixture, extra=""), {key:True}):
                (root/"criteria.json").write_bytes(encode(bad))
                with self.assertRaises(Halt):
                    grading.criteria(root, orders)
            (root/"criteria.json").write_bytes(encode(fixture))
            (root/key).write_bytes(b'[]')
            seen = grading.snapshot(root, grading.criteria(root, orders))
            (root/key).write_bytes(b'[1]')
            self.assertEqual(seen[key], b'[]')
            with self.assertRaises(Halt):
                grading.snapshot(root, fixture)

    def test_resealed_out_of_order_events(self):
        path = ROOT/"records/e45/products/contrast/patch/runs/dispatch"
        proof = audit(path)
        grading.check_dispatch(path, proof, "module.py.txt")
        with TemporaryDirectory() as td:
            f = Path(td)/"events.jsonl"
            rows = read(path/f.name).splitlines(keepends=True)
            rows[1], rows[3] = rows[3], rows[1]
            f.write_bytes(b"".join(rows))
            with self.assertRaises(Halt):
                grading.check_dispatch(f.parent, proof, "module.py.txt")

    def test_grade_cannot_publish_partial_campaign(self):
        def partial(source, root, exam, output):
            output.mkdir()
            (output/"invalid").touch()
            raise Halt("invalid run")
        with TemporaryDirectory() as td, patch.object(grading, "_grade", partial):
            final = Path(td)/"report"
            with self.assertRaises(Halt):
                grading.grade(None, None, None, final)
            self.assertFalse(final.exists())
            self.assertEqual(list(Path(td).iterdir()), [])


class ReviewClose(unittest.TestCase):
    def test_no_open_incomplete_or_edited_reviews(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            exam = root/"exam"
            exam.mkdir()
            (root/"blind.json").write_bytes(encode({"x": {}}))
            a, b = (root/("review-"+n+".json") for n in ("a","b"))
            a.write_bytes(encode({"x": dict(accept=False, reason="unsupported")}))
            b.write_bytes(encode({}))
            with self.assertRaises(Halt):
                grading.opinions(exam, close=True)
            b.write_bytes(encode({"x": dict(accept=True, reason="sufficient")}))
            with self.assertRaises(Halt):
                grading.opinions(exam)
            grading.opinions(exam, close=True)
            self.assertEqual(len(grading.opinions(exam)), 2)
            b.write_bytes(encode({"x": dict(accept=True, reason="edited")}))
            with self.assertRaises(Halt):
                grading.opinions(exam)
            with self.assertRaises(Halt):
                grading.opinions(exam, close=True)
