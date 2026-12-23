"""E31 production adapter. Exercise the installed Core, never a simulated model."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cpe.plant import Halt, Plant, decode, digest, encode, read
from cpe_front import core
from test_orders import ASSETS, MAINT, zipped


class CorePortTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.samples = core.examples()

    def job(self, key):
        order = self.samples[key]
        return self.root/key, order["request"], order["filename"], order["data"]

    def test_installed_profiles_reach_publication(self):
        jobs = [self.job(k) for k in self.samples if k != "software"]
        jobs.append((self.root/"maintenance", MAINT, "保全.zip", zipped(ASSETS)))
        kinds = set()
        for args in jobs:
            with self.subTest(order=args[0].name):
                spec = core.check(*args[1:])
                kinds.add(spec["kind"])
                result = core.produce(*args)
                self.assertEqual(result["status"], "Delivered")
                self.assertEqual(result["kind"], spec["kind"])
                self.assertEqual(result, core.verify(*args))
                self.assertEqual(result["sha256"], digest(core.delivery(*args)))
                self.assertEqual(result["g1"], digest(read(args[0]/"runs/job/g1.json")))
        self.assertEqual(kinds, {r["kind"] for r in core.catalog()} - {"software"})

    def test_preserves_qa_and_rejects_unapproved_inputs(self):
        root, request, name, data = self.job("ops")
        for values in [(request, name, data + b" "), (request+"・追加", name, data),
                       (request, name, encode(dict(decode(data), gold={}))),
                       (request, "../name.json", data),
                       (request, "name.zip", zipped({"../sheet.csv": "bad"})),
                       ("予測を実施", "table.csv", b"id,score\nA,1\n")]:
            with self.assertRaises(Halt):
                core.check(*values)
        with self.assertRaises(Halt):
            core.produce(root, request, name, data, "unregistered")
        with self.assertRaises(Halt):
            core.delivery(root, request, name, data)

    def test_inspection_and_manifest_binding_on_download(self):
        args = self.job("pilot")
        core.produce(*args, "coverage")
        with self.assertRaises(Halt):
            core.delivery(*args, "title-first")
        path = args[0]/"runs/job"
        bad = encode(dict(target="0"*64, gate="0"*64))
        (path/"permit.json").write_bytes(bad)
        manifest = decode(read(path/"manifest.json"))
        manifest["permit.json"] = digest(bad)
        (path/"manifest.json").write_bytes(encode(manifest))
        with self.assertRaises(Halt):
            core.delivery(*args, "coverage")

    def test_stop_is_per_plant_and_cannot_expose_pending_items(self):
        first, second = self.job("ops"), self.job("pilot")
        Plant(first[0]).stop()
        with self.assertRaises(Halt):
            core.produce(*first)
        self.assertFalse((first[0]/"runs/job").exists())
        self.assertEqual(core.produce(*second)["status"], "Delivered")
        Plant(second[0]).stop()
        with self.assertRaises(Halt):
            core.delivery(*second)

    def test_failed_qa_never_transfers_intermediate_results(self):
        args = self.job("expense")
        with patch("cpe.orders.runtime.inspect", side_effect=Halt("private cause")):
            result = core.produce(*args)
        self.assertEqual(result["status"], "Blocked")
        self.assertNotIn("private", str(result))
        self.assertIsNone(result["filename"])
        with self.assertRaises(Halt):
            core.delivery(*args)

    def test_software_has_a_bounded_request_and_no_equipment_fallback(self):
        _, req, name, data = self.job("software")
        with patch.dict("os.environ", {"E9_Q40": ""}), self.assertRaises(Halt):
            core.check(req, name, data)
        # Preflight alone: neither checkout credentials nor inference are needed.
        with patch.object(core, "_available", return_value=True):
            self.assertEqual(core.check(req, name, data)["products"], ["solution.py"])
            with self.assertRaises(Halt):
                core.check(req+"?", name, data)
            with self.assertRaises(Halt):
                core.check(req, name, encode(dict(decode(data), model="requested")))
