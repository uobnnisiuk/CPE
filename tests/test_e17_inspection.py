"""Exercise both selection inspectors on controls independent of production."""
import csv
import io
from itertools import combinations
import json
from pathlib import Path
from random import Random
import subprocess
import sys
import unittest

from cpe.orders import inspector, properties


ROOT = Path(__file__).resolve().parents[1]/"cpe"/"orders"
SOURCE = ('効果,案件,工数,種別\r\n4,B,3,x\r\n004,A,03,y\r\n'
          '4,"C,工",2,x\r\n7,D,5,y\r\n0,E,1,"x""y"\r\n')
CHOICES = '上限,候補,消費量,価値\n3,"C,工",2,4\n5,A,3,4\n5,"C,工",2,4\n7,"C,工",2,4\n7,D,5,7\n'
SCENARIOS = ('上限,選定数,消費合計,残枠,価値合計,価値増分\n1,0,0,1,0,0\n3,1,2,1,4,4\n'
             '5,2,5,0,8,4\n7,2,7,0,11,3\n')
REPORT = ('効果の最大化案\n候補 案件（5件）／制約 工数\n'
          '上限 1　選定 0件　消費 0　残枠 1　価値 0（増分 0）\n'
          '上限 3　選定 1件　消費 2　残枠 1　価値 4（増分 4）\n'
          '上限 5　選定 2件　消費 5　残枠 0　価値 8（増分 4）\n'
          '上限 7　選定 2件　消費 7　残枠 0　価値 11（増分 3）\n'
          '各上限は独立した提案です。\n')


def example():
    goods = {"choices.csv": CHOICES, "scenarios.csv": SCENARIOS, "decision.txt": REPORT}
    return dict(request="添付CSVから、案件を候補に、 工数の上限1、3、5、7で効果の合計を最大化する選定案を作成してください。",
                files={"tasks.CSV": SOURCE}, products=goods,
                contract=dict(kind="selection", csv="tasks.CSV", key="案件", cost="工数",
                              score="効果", limits=[1, 3, 5, 7], products=sorted(goods)))


class SelectionInspection(unittest.TestCase):
    def inspect(self, row, accepted):
        for script in ("inspector.py", "properties.py"):
            with self.subTest(script=script):
                output = subprocess.run([sys.executable, "-I", "-B", str(ROOT/script)],
                                        input=json.dumps(row).encode(), check=True,
                                        capture_output=True, timeout=5, env={})
                result = json.loads(output.stdout)
                if accepted:
                    self.assertEqual(result, dict(verdict="Pass", checked=sorted(row["products"]),
                                                  errors=[]))
                else:
                    self.assertIn(result["verdict"], {"Fail", "Inconclusive"})

    def test_source_and_order(self):
        self.inspect(example(), True)
        for old, new in (("案件,工数", "案件,案件"), ("3,x", "0,x"), ("4,B", "４,B"), ("4,B", "4,A"),
                         ("4,B", '4,Q"B'), ('"x""y"', "=formula"), ("7,D", "9,D")):
            with self.subTest(new=new):
                row = example()
                row["files"]["tasks.CSV"] = SOURCE.replace(old, new)
                self.inspect(row, False)
        for change in (dict(limits=[True, 3, 5, 7]), dict(limits=[1, 3, 5, 8]),
                       dict(extra="new"), dict(score="種別")):
            row = example()
            row["contract"].update(change)
            self.inspect(row, False)
        row = example()
        row["request"] += "追加"
        self.inspect(row, False)
        row = example()
        row["products"].pop("decision.txt")
        self.inspect(row, False)

    def test_consistent_but_wrong_ties(self):
        # Equally valuable, unnecessarily expensive.
        row = example()
        goods = row["products"]
        goods["choices.csv"] = CHOICES.replace('3,"C,工",2,4', '3,A,3,4')
        goods["scenarios.csv"] = SCENARIOS.replace("3,1,2,1", "3,1,3,0")
        goods["decision.txt"] = REPORT.replace("消費 2　残枠 1", "消費 3　残枠 0")
        self.inspect(row, False)
        # Equal spend and value, wrong lexical tie.
        row = example()
        row["products"]["choices.csv"] = CHOICES.replace("5,A", "5,B")
        self.inspect(row, False)

    def test_feasible_but_suboptimal(self):
        row = example()
        out = row["products"]
        out["choices.csv"] = CHOICES.replace('7,"C,工",2,4\n7,D,5,7', '7,A,3,4\n7,B,3,4')
        out["scenarios.csv"] = SCENARIOS.replace("7,2,7,0,11,3", "7,2,6,1,8,0")
        out["decision.txt"] = REPORT.replace("消費 7　残枠 0　価値 11（増分 3）", "消費 6　残枠 1　価値 8（増分 0）")
        self.inspect(row, False)

    def test_large_identifiers_and_scores(self):
        ids = [json.dumps([f"{n:03}", "材料" * 50], ensure_ascii=False) for n in range(128)]
        items = {name: (1 + i % 32, 999999999000) for i, name in enumerate(ids)}
        args = (items, [1, 50, 2000], "key", "cost", "score")
        output = inspector.selection_outputs(*args)
        self.assertTrue(properties.selection_valid(output, *args))
        output["scenarios.csv"] += "\n"
        self.assertFalse(properties.selection_valid(output, *args))

    def test_mutations(self):
        for name, old, new in (("choices.csv", "5,A", '5,"A"'),
                               ("choices.csv", "5,A,3,4", "5,A,3,4\n5,A,3,4"),
                               ("choices.csv", "5,A,3,4", "5,A,03,4"),
                               ("scenarios.csv", "11,3", "11,4"),
                               ("decision.txt", "（増分 3）", "（増分 4）")):
            row = example()
            row["products"][name] = row["products"][name].replace(old, new)
            self.inspect(row, False)

    def test_small_sets_by_enumeration(self):
        random = Random(17)
        limits = [1, 2, 4, 7, 12]
        for _ in range(32):
            keys = sorted(random.sample(["A", "AA", "0", "01", "1", "2", "A2", "X"], 7))
            items = {k: (random.randrange(1, 6), random.randrange(5)) for k in keys}
            feasible = [(-sum(items[k][1] for k in group), sum(items[k][0] for k in group), group)
                        for n in range(len(keys) + 1) for group in combinations(keys, n)]
            out = inspector.selection_outputs(items, limits, "id", "cost", "score")
            self.assertTrue(properties.selection_valid(out, items, limits, "id", "cost", "score"))
            rows = list(csv.reader(io.StringIO(out["choices.csv"])))[1:]
            for limit in limits:
                chosen = tuple(r[1] for r in rows if r[0] == str(limit))
                self.assertEqual(chosen, min(t for t in feasible if t[1] <= limit)[2])
