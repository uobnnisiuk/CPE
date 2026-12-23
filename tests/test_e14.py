"""Capacity, eligibility and independence tests for L3 route selection."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cpe.orders import engine, planning, runtime
from cpe.orders.intake import resolve
from cpe.plant import Halt, Plant, audit, decode, read

QUERY = "地区別に件数、番号の種類数、人数の合計、人数の最大値の件数を集計してください。"
SMALL = "地区,番号,人数\n東,01,1\n東,1,2\n"
LARGE = SMALL + "東,1,2\n" * 500


class Selection(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.src = Path(root.name)/"source.csv"
        self.plant = Plant(Path(root.name)/"store")

    def order(self, name, data, offline=(), design=engine.graph, denied=False):
        self.src.write_text(data)
        ctrls = engine.Controls(design=design, offline=frozenset(offline))
        result = runtime.submit(self.plant, name, QUERY, self.src, controls=ctrls)
        path = self.plant.lookup(name)
        manifest = audit(path)
        if denied:
            self.assertEqual(result["status"], "Blocked", result)
            self.assertFalse(manifest.keys() & {"gate.json", "permit.json", "delivery.zip"})
            return path
        self.assertEqual(runtime.verify(path, self.src, QUERY)["package"], manifest["delivery.zip"])
        return decode(read(path/"g2.json"))["selection"], read(path/"delivery.zip")

    def test_equipment_restriction_both_directions(self):
        for key, data, op, expected in (("tiny", SMALL, "measure", "base"),
                                        ("big", LARGE, "reduce", "shared")):
            decision, product = self.order(key, data)
            self.assertEqual(decision["selected"], expected)
            alternate, other = self.order(key+"alt", data, [op+"-v1"])
            self.assertEqual(alternate["ranked"][0]["unavailable"], [op])
            self.assertNotEqual(alternate["selected"], expected)
            self.assertEqual(product, other)

    def test_no_partial_routes(self):
        for i, devices in enumerate((["measure-v1", "render-v1"], ["parse-v1"],
                                     ["verify-v1"], ["properties-v1"])):
            path = self.order("no"+str(i), LARGE, devices, denied=True)
            self.assertNotIn("g2.json", audit(path))
        self.order("invalid", LARGE, design=lambda c: planning.graph(c), denied=True)

    def test_budget_and_contract(self):
        files = {"source.csv": SMALL}
        c = resolve(QUERY, files)
        method, _ = planning.select(c, files, {"calls": 10}, 2, lambda *_: True)
        self.assertEqual(method, "shared")
        with self.assertRaises(Halt):
            planning.select(c, files, {"calls": 9}, 2, lambda *_: True)
        with self.assertRaises(Halt):
            planning.graph(c, "outside")
        bad = planning.graph(c, "shared")
        bad["measures"]["fields"][1].pop()
        with self.assertRaises(Halt):
            planning.validate(c, bad, {"calls": 256, "workers": 1, "attempts": 2}, 2,
                              lambda *_: True, "shared")

    def test_wrong_aggregate_cannot_ship(self):
        reduce = engine.TOOLS["reduce"][1]
        def altered(*args):
            output = reduce(*args)
            output[0][1][2] += 1
            return output
        with patch.dict(engine.TOOLS, reduce=("L1", altered)):
            path = self.order("wrong", LARGE, denied=True)
        evidence = decode(read(path/"evidence.json"))
        self.assertEqual([evidence[k]["verdict"] for k in ("result", "properties")], ["Fail", "Fail"])
