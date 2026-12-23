"""Synthetic model and independent receipt to test separation of roles."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from cpe import commission, stock
from cpe.generative import plugins, runtime
from cpe.generative.llama import Local
from cpe.plant import Halt, Plant, decode, digest, encode, read, version
from test_graph_e6 import Inject


class Commission(unittest.TestCase):
    def setUp(self):
        area = TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.plant = Plant(self.root/"plant")
        self.order = Path(__file__).resolve().parents[1]/"examples/e24/survey.json"
        self.qa = self.root/"qa.json"
        self.qa.write_bytes(encode(dict(contract="examples/1", attachment=digest(read(self.order)),
              policy=decode(read(self.order.parent/"checks"/self.order.name)))))
        model = Inject([dict(net="sum(adjustments)", peak="max(abs(adjustments))",
                             travel="sum(abs(adjustments))")])
        model.profile = Local("q40").profile
        result = runtime.submit(self.plant, "task", decode(read(self.order))["request"], self.order, model,
                                selection=plugins.Selection(harness="synthesis"), route="single",
                                assurance=self.qa, expected_assurance=digest(read(self.qa)))
        self.assertEqual(result["status"], "Delivered")
        self.run_path = self.plant.lookup("task")
        self.receipt = self.root/"grade.json"
        self.pass_row = dict(accepted=True, delivered=True, inconclusive=False, false_accept=False,
                             public="Pass", private="Pass", task="survey", status="Delivered",
                             public_checked=5, private_checked=24, private_hash=version("fixture"),
                             manifest=digest(read(self.run_path/"manifest.json")))
        self.out = self.root/"out"

    def propose(self, approval=None, **changes):
        data = dict(task=dict(self.pass_row, **changes))
        self.receipt.write_bytes(encode(data))
        return commission.propose(self.run_path, self.order, self.qa, self.receipt,
                                  approval or version(data), self.out)

    def test_propose_and_withdraw_need_explicit_installation(self):
        approved = self.propose()
        self.assertFalse((self.plant.root/"stock.json").exists())
        path = self.out/"edition.json"
        commission.activate(self.plant.root, path, approved)
        key = next(iter(stock.current(self.plant, approved)["entries"]))
        pin = commission.withdraw(path, approved, [key], "test", self.root/"stop")
        self.assertFalse(stock.current(self.plant, approved)["withdrawn"])
        commission.activate(self.plant.root, self.root/"stop"/"edition.json", pin)
        self.assertIn(key, stock.current(self.plant, pin)["withdrawn"])

    def test_untrusted_or_negative_verdict_and_source_drift(self):
        for change in (dict(approval="a"*64), dict(private_checked=23), dict(accepted=False),
                       dict(manifest="1"*64), dict(task="other"), dict(inconclusive=True)):
            with self.assertRaises(Halt):
                self.propose(**change)
        (self.run_path/"evidence.json").write_bytes(b"{}")
        with self.assertRaises(Halt):
            self.propose()
        self.assertFalse(self.out.exists())
