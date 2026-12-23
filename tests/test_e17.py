"""Controlled calibration and fail-closed behavior. No final cases."""
import itertools
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from cpe.orders import engine, runtime
from cpe.orders.profiles import selection
from cpe.plant import Plant, audit, decode, read

ORDER = "案件を候補に、工数の上限3、10で効果の合計を最大化する選定案を作成してください。"
DATA = "案件,工数,効果\nC,5,8\nA,6,10\nB,5,8\n"


class Advice(unittest.TestCase):
    def test_exact_with_ties(self):
        oracle = random.Random(17)
        for _ in range(80):
            rows = [[str(i), oracle.randrange(1, 8), oracle.randrange(10)]
                    for i in range(oracle.randrange(1, 10))]
            all_sets = [list(part) for n in range(len(rows)+1)
                        for part in itertools.combinations(rows, n)]
            for cap in (1, 4, 9, 14):
                best = min((-sum(r[2] for r in part), sum(r[1] for r in part), part)
                           for part in all_sets if sum(r[1] for r in part) <= cap)
                self.assertEqual(selection.choose(rows, cap), [cap, best[2]])

    def setUp(self):
        area = TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.attachment = Path(area.name)/"items.csv"
        self.plant = Plant(Path(area.name)/"plant")

    def run_job(self, name, data=DATA, request=ORDER, denied=True, offline=()):
        self.attachment.write_text(data)
        stats = runtime.submit(self.plant, name, request, self.attachment,
                               controls=engine.Controls(offline=frozenset(offline)))
        path = self.plant.lookup(name)
        receipt = audit(path)
        if denied:
            self.assertEqual(stats["status"], "Blocked", stats)
            self.assertFalse(receipt.keys() & {"delivery.zip", "gate.json", "permit.json"})
        else:
            self.assertEqual(stats["status"], "Delivered", stats)
            self.assertEqual(runtime.verify(path, self.attachment, request)["status"], "Verified")
        return path

    def test_independent_limits_and_assembly(self):
        path = self.run_job("book", denied=False)
        with ZipFile(path/"delivery.zip") as z:
            self.assertEqual(z.read("choices.csv").decode(),
                             "上限,候補,消費量,価値\n10,B,5,8\n10,C,5,8\n")
            self.assertIn("3,0,0,3,0,0\n10,2,10,0,16,16\n", z.read("scenarios.csv").decode())
        self.run_job("order", "案件,工数,効果\nB,5,8\nC,5,8\nA,6,10\n", denied=False)
        self.assertEqual(read(path/"delivery.zip"), read(self.plant.lookup("order")/"delivery.zip"))

    def test_rejected_intake_and_sources(self):
        for i, limits in enumerate(["0", "03", "2001", "7、7", "7、2", "1、2、3、4、5、6"]):
            self.run_job("bad"+str(i), request=ORDER.replace("3、10", limits))
        for i, extra in enumerate(["A,7,3", "D,0,5", "D,1,0.5", "=D,3,4", "D,5,1000000000"]):
            self.run_job("rows"+str(i), DATA+extra+"\n")
        self.run_job("many", DATA+"".join(f"x{i},1,1\n" for i in range(126)))
        self.run_job("empty", DATA.splitlines()[0])
        self.run_job("repeat", request=ORDER.replace("工数", "案件"))
        self.run_job("execute", request=ORDER+"採用案件へ発注してください。")
        for i, op in enumerate(("verify", "properties", "candidates")):
            self.run_job("omit"+str(i), offline=[op+"-v1"])

    def test_suboptimal_but_consistent_deliverables_denied(self):
        def less(items, cap):
            return [cap, items[:1] if cap == 10 else []]
        with patch.dict(engine.TOOLS, choose=("L1", less)):
            path = self.run_job("suboptimal", offline=["frontier-v1"])
        proof = decode(read(path/"evidence.json"))
        for key in ("result", "properties"):
            self.assertEqual(proof[key]["verdict"], "Fail")
