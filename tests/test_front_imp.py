"""Owner-front IMP bridge, using the real synthetic E1 lot and Core release path."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cpe.plant import Halt, Plant, decode, digest, encode, read, version
from cpe_front import improve


class ImpBridgeTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.trial = self.root/"experiment"
        self.contract = improve.proposal()

    def test_real_pair_and_new_lot_after_selection(self):
        result = improve.experiment(self.trial, self.contract)
        self.assertEqual(improve.verify(self.trial, self.contract), result)
        self.assertEqual(result["contract"], version(self.contract))
        self.assertTrue(result["eligible"])
        self.assertEqual(result["action"], "CanaryEligible")
        before, after = result["before"], result["after"]
        self.assertLess(after["calls"], before["calls"])
        self.assertLess(after["rework"], before["rework"])
        self.assertEqual(after["sha256"], before["sha256"])
        path = self.trial/"runs"/"imp"
        self.assertEqual(result["evidence"], digest(read(path/"manifest.json")))
        self.assertEqual(decode(read(path/"effect.json"))["active"]["strategy"], "title-first")
        self.assertFalse((path/"delivery.json").exists())
        for i, previous in enumerate([after, before]):
            fresh = self.root/str(i)
            measurement = improve.measure(fresh, previous["strategy"])
            for field in ("status", "verified", "calls", "rework", "inferences", "sha256"):
                self.assertEqual(measurement[field], previous[field])
            self.assertTrue((fresh/"runs"/"job"/"permit.json").exists())
        with self.assertRaises(Halt):
            improve.experiment(self.trial, self.contract)

    def test_scope_and_budget_are_fixed_before_execution(self):
        for change in (dict(skip_qa=True), dict(threshold="ok"), dict(candidate="custom"),
                       dict(budget="unlimited"), dict(inputs="a"*64)):
            with self.subTest(change=change), self.assertRaises(Halt):
                improve.experiment(self.trial, self.contract | change)
        self.assertFalse(self.trial.exists())
        with self.assertRaises(Halt):
            improve.measure(self.trial, "custom")
        self.assertFalse(any((self.trial/"runs").iterdir()))

    def test_reviewer_unavailable_is_not_eligible(self):
        with patch.object(improve, "_verified", side_effect=Halt("unavailable")):
            with self.assertRaises(Halt):
                improve.experiment(self.trial, self.contract)
        self.assertFalse((self.trial/"runs"/"imp"/"approval.json").exists())

    def test_stop_before_and_during_experiment(self):
        plant = Plant(self.trial)
        plant.stop()
        with self.assertRaises(Halt):
            improve.experiment(self.trial, self.contract)
        self.assertFalse(any(plant.runs.iterdir()))
        plant.resume()
        run = improve.line.run

        def stop_between(*args, **kwargs):
            result = run(*args, **kwargs)
            plant.stop()
            return result

        with patch.object(improve.line, "run", stop_between), self.assertRaises(Halt):
            improve.experiment(self.trial, self.contract)
        self.assertTrue((plant.runs/"control"/"delivery.json").exists())
        self.assertFalse((plant.runs/"shadow").exists())
        self.assertFalse((plant.runs/"imp"/"approval.json").exists())

    def test_changed_contract_or_resealed_role_cannot_authorize(self):
        improve.experiment(self.trial, self.contract)
        with self.assertRaises(Halt):
            improve.verify(self.trial, self.contract | dict(scope="other"))
        imp = self.trial/"runs"/"imp"
        path = imp/"events.jsonl"
        data = read(path).replace(b'"sender": "QA"', b'"sender": "IMP"')
        self.assertNotEqual(read(path), data)
        path.write_bytes(data)
        seal = imp/"manifest.json"
        seal.write_bytes(encode(decode(read(seal)) | {"events.jsonl": digest(data)}))
        with self.assertRaises(Halt):
            improve.verify(self.trial, self.contract)

    def test_reject_non_improvement(self):
        compare = improve.meta.compare

        def non_equivalent(*args):
            return compare(*args) | dict(equivalent=False)

        with patch.object(improve.meta, "compare", non_equivalent):
            result = improve.experiment(self.trial, self.contract)
        self.assertFalse(result["eligible"])
        self.assertEqual(result["action"], "Reject")
        with self.assertRaises(Halt):
            improve.verify(self.trial, self.contract)
