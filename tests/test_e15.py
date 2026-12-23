"""Whole-order tests on small development inputs. No exam answers."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from cpe.orders import engine, runtime
from cpe.plant import Plant, audit, decode, read

QUERY = "棚別に冊数の計画実績を照合し、"
ALL = "差異表、概況報告、要確認一覧"
PLAN = "棚,冊数\n001,7\n1,1\nA,0\n1,2\n"
ACTUAL = "冊数,棚\n0,1\n0,B\n7,001\n"


class Comparison(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.plant = Plant(Path(tmp.name)/"work")
        self.src = Path(tmp.name)/"sources.zip"

    def order(self, name, labels=ALL, actual=ACTUAL, ok=True, controls=engine.Controls()):
        with ZipFile(self.src, "w") as archive:
            archive.writestr("actual.csv", actual.encode())
            archive.writestr("plan.csv", PLAN.encode())
        request = QUERY + labels + "を作成してください。"
        summary = runtime.submit(self.plant, name, request, self.src, controls=controls)
        path = self.plant.lookup(name)
        files = audit(path)
        if not ok:
            self.assertEqual(summary["status"], "Blocked", summary)
            self.assertFalse(files.keys() & {"permit.json", "gate.json", "delivery.zip"})
            return path
        self.assertTrue(summary["first_pass"], summary)
        self.assertEqual(runtime.verify(path, self.src, request)["package"], files["delivery.zip"])
        return path

    def test_shared_parents_and_exact_selection(self):
        complete = self.order("both")
        other = self.order("reverse", controls=engine.Controls(choose_ready=max))
        self.assertEqual(read(other/"delivery.zip"), read(complete/"delivery.zip"))
        with ZipFile(complete/"delivery.zip") as z:
            self.assertEqual(z.read("review.csv").decode().splitlines()[1:],
                             ["1,A,0,0,0,計画のみ", "2,B,0,0,0,実績のみ", "3,1,3,0,-3,両方"])
            self.assertIn('最初の確認対象 ["A"]（計画のみ、差異 0）', z.read("brief.txt").decode())
        g3 = decode(read(complete/"g3.json"))["lineage"]
        for child in ("comparison.csv", "exceptions", "brief.txt"):
            self.assertEqual(g3[child]["parents"]["joined"], g3["joined"]["output"])
        for label, product in (("差異表", "comparison.csv"), ("要確認一覧", "review.csv"),
                               ("概況報告", "brief.txt")):
            path = self.order(product.split(".")[0], label)
            g2 = decode(read(path/"g2.json"))["steps"]
            self.assertEqual(g2["qa"]["deps"], [product])
            self.assertEqual("exceptions" in g2, product != "comparison.csv")
            with ZipFile(path/"delivery.zip") as z:
                self.assertEqual(z.namelist(), [product])

    def test_deny_unsupported_and_invalid_sources(self):
        for idx, label in enumerate(("差異表、メール送信", "差異表、差異表", "原因分析", "")):
            self.order("label"+str(idx), label, ok=False)
        for idx, data in enumerate(("棚,冊数\n", ACTUAL.replace("冊数", "本"),
                                    ACTUAL.replace("7,", "1.0,"), ACTUAL.replace("B", "=1"))):
            self.order("source"+str(idx), actual=data, ok=False)

    def test_inspection_of_every_product(self):
        for i, op in enumerate(("review", "details", "brief")):
            original = engine.TOOLS[op][1]
            with patch.dict(engine.TOOLS, {op: ("L1", lambda *a: original(*a)+"extra\n")}):
                path = self.order("wrong"+str(i), ok=False)
            proof = decode(read(path/"evidence.json"))
            self.assertEqual([proof[k]["verdict"] for k in ("result", "properties")], ["Fail", "Fail"])

    def test_ambiguous_preamble_must_not_cancel_two_deviations(self):
        from cpe.orders.intake import resolve
        from cpe.plant import Halt
        plan = "添付CSVから,月,費用\nA,1,8\nB,1,1\n"
        actual = "添付CSVから,月,費用\nA,1,1\nB,1,8\n"
        tables = {"plan.csv": plan, "actual.csv": actual}
        query = "月別に費用の計画実績を照合し、要確認一覧を作成してください"
        for request, files, name, candidate in (
            (query, tables, "review.csv", "順位,月,計画,実績,差異,照合区分\n"),
            ("月別に費用の合計を集計してください", {"source.csv": plan}, "totals.csv", "月,total\n1,9\n"),
            ("月別に件数を集計してください", {"source.csv": plan}, "metrics.csv", "月,件数\n1,2\n"),
        ):
            contract = resolve(request, files)
            original = dict(request=request, files=files, contract=contract, products={name: candidate})
            ambiguous = dict(original, request="添付CSVから、"+request)
            with self.assertRaises(Halt):
                resolve(ambiguous["request"], files)
            for inspect in (engine.independent, engine.predicates):
                self.assertEqual(inspect(original)["verdict"], "Pass")
                self.assertNotEqual(inspect(ambiguous)["verdict"], "Pass")
        # Reordering two keys identifies both columns unambiguously.
        with ZipFile(self.src, "w") as z:
            for filename, text in tables.items():
                z.writestr(filename, text)
        for name, prefix, expect in (("ambiguous", "添付CSVから、", "Blocked"),
                                     ("explicit", "月、添付CSVから別に", "Delivered")):
            order = prefix + (query if name == "ambiguous" else query.split("別に")[1])
            row = runtime.submit(self.plant, name, order, self.src)
            self.assertEqual(row["status"], expect)
            path = self.plant.lookup(name)
            if expect == "Delivered":
                with ZipFile(path/"delivery.zip") as z:
                    self.assertEqual(len(z.read("review.csv").splitlines()), 3)
            else:
                self.assertFalse(audit(path).keys() & {"gate.json", "permit.json", "delivery.zip"})
