"""Mutation tests use an unrelated synthetic lot and no production demo labels."""
import json
import unittest
from unittest.mock import patch

from cpe.orders import engine, devices
from cpe.orders.intake import resolve
from cpe.orders.runtime import passed
from cpe.plant import Halt


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.files = {
            "rules.md": "2024-02-29\n8分以上はHIGH、1〜7分はNORMAL、0分はNONE。\n"
                        "納品物 summary.json work_orders.csv report.md",
            "assets.csv": "equipment_id,name\nC,三号\nB,二号\nA,一号\nD,四号\nE,五号\n",
            "source.csv": ("event_id,equipment_id,kind,duration_min\n"
                           "a,C,unplanned,0\nb,B,planned,55\nc,D,unplanned,7\n"
                           "d,B,unplanned,3\ne,A,unplanned,8\nf,B,unplanned,5\n"),
        }
        self.contract = dict(kind="maintenance", date="2024-02-29", high=8,
                             master="assets.csv", events="source.csv", spec="rules.md",
                             products=["report.md", "summary.json", "work_orders.csv"])
        rows = devices.aggregate(devices.load_table(self.files["assets.csv"]),
                                 devices.load_table(self.files["source.csv"]))
        ranked = devices.prioritize(rows, 8)
        self.products = {"report.md": devices.report(ranked, self.contract["date"]),
                         "summary.json": devices.summary(ranked, self.contract["date"]),
                         "work_orders.csv": devices.orders(ranked)}

    def inspect(self, products):
        return engine.independent(dict(request="日報、停止集計、作業票を作成してください。",
                                       files=self.files, contract=self.contract, products=products))

    def test_boundary_and_ties(self):
        self.assertTrue(passed(self.inspect(self.products), self.products))
        doc = json.loads(self.products["summary.json"])
        self.assertEqual(doc["total_unplanned_minutes"], 23)
        self.assertEqual(doc["total_unplanned_count"], 5)
        self.assertEqual([r["priority"] for r in doc["equipment"]],
                         ["HIGH", "HIGH", "NONE", "NORMAL", "NONE"])
        self.assertEqual([r.split(",")[0] for r in self.products["work_orders.csv"].splitlines()[1:]],
                         ["A", "B", "D"])

    def test_product_mutations(self):
        for name, original, replacement in (
            ("summary.json", '"unplanned_count": 1', '"unplanned_count": true'),
            ("summary.json", '"total_unplanned_minutes": 23', '"total_unplanned_minutes": 23.0'),
            ("summary.json", '"date":', '"date":"x","date":'),
            ("summary.json", '"NONE"', '"NORMAL"'),
            ("work_orders.csv", "B,HIGH", "A,HIGH"),
            ("work_orders.csv", "確認し", "修正し"),
            ("report.md", "確定できません", "確定できます"),
            ("report.md", "保全作業票", "保全作業票\n原因は確定済みです。"),
        ):
            with self.subTest(name=name, change=replacement):
                candidate = self.products.copy()
                self.assertIn(original, candidate[name])
                candidate[name] = candidate[name].replace(original, replacement, 1)
                self.assertEqual(self.inspect(candidate)["verdict"], "Fail")
        self.assertEqual(self.inspect({})["verdict"], "Fail")

    def test_inconsistent_date_or_threshold(self):
        self.contract["high"] = 9
        self.assertEqual(self.inspect(self.products)["verdict"], "Inconclusive")
        self.contract.update(high=8, date="2025-02-28")
        self.assertEqual(self.inspect(self.products)["verdict"], "Inconclusive")

    def test_different_columns_and_quoting(self):
        request = "地区別に戸数の合計をCSVで作成してください。"
        files = {"data.csv": '地区,戸数\nB,5\n"A,a",1\nB,7\n'}
        contract = resolve(request, files)
        product = devices.group_sum(devices.load_table(files["data.csv"]), "地区", "戸数")
        self.assertEqual(product, '地区,total\n"A,a",1\nB,12\n')
        self.assertTrue(passed(engine.independent(dict(request=request, files=files,
                                    contract=contract, products={"totals.csv": product})), ["totals.csv"]))

    def test_missing_inspection_and_cycles(self):
        family = engine.FAMILIES["maintenance"]
        with patch.dict(family.RECIPES, ranked=("priority", ["ranked"], ["$high"])):
            with self.assertRaises(Halt):
                engine.graph(self.contract)
        with self.assertRaises(Halt):
            engine.OrderXRI.perform(None, "L1", "verify", "qa", {})
