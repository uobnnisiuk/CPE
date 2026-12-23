"""Inspector-only exercises with hand-computed fixtures, separate from production runs."""
from copy import deepcopy
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]/"cpe"/"orders"
FILES = {
    "plan.csv": '部門,月,費用,備考\nA,01,08,旧\nA,1,4,旧\nB,1,0,旧\n"C,工",1,5,旧\nD,1,3,旧\nA,01,2,新\n',
    "actual.csv": "費用,月,部門\r\n4,1,A\r\n6,1,D\r\n5,1,E\r\n1,01,A\r\n",
}
LABELS = {"review.csv": "要確認一覧", "brief.txt": "概況報告", "comparison.csv": "差異表"}
HEADER = "部門,月,計画,実績,差異,照合区分\n"
GOODS = {
    "comparison.csv": HEADER + (
        'A,01,10,1,-9,両方\nA,1,4,4,0,両方\nB,1,0,0,0,計画のみ\n'
        '"C,工",1,5,0,-5,計画のみ\nD,1,3,6,3,両方\nE,1,0,5,5,実績のみ\n'),
    "review.csv": "順位," + HEADER + (
        '1,"C,工",1,5,0,-5,計画のみ\n2,E,1,0,5,5,実績のみ\n3,B,1,0,0,0,計画のみ\n'
        '4,A,01,10,1,-9,両方\n5,D,1,3,6,3,両方\n'),
    "brief.txt": (
        '費用の計画実績照合\n集計単位 部門、月\n計画合計 22\n実績合計 16\n差異合計 -6\n'
        '照合対象 6組（両方 3、計画のみ 2、実績のみ 1）\n要確認 5組\n'
        '最初の確認対象 ["C,工","1"]（計画のみ、差異 -5）\n'),
}


def fixture(names=LABELS):
    listing = "、".join(LABELS[k] for k in names)
    return dict(request=f"添付CSVから、部門、月別に 費用の計画実績を照合し、{listing}を作成してください。",
                contract=dict(kind="comparison", groups=["部門", "月"], column="費用",
                              plan="plan.csv", actual="actual.csv", products=sorted(names)),
                files=FILES.copy(), products={k: GOODS[k] for k in names})


class ComparisonInspection(unittest.TestCase):
    def inspect(self, payload, accepted):
        for name in ("inspector.py", "properties.py"):
            with self.subTest(inspector=name):
                output = subprocess.run([sys.executable, "-I", "-B", str(ROOT/name)],
                                        input=json.dumps(payload).encode(), check=True,
                                        capture_output=True, timeout=5, env={})
                result = json.loads(output.stdout)
                if accepted:
                    self.assertEqual(result, dict(verdict="Pass", checked=sorted(payload["products"]),
                                                  errors=[]))
                else:
                    self.assertIn(result["verdict"], {"Fail", "Inconclusive"})

    def test_all_product_combinations(self):
        for n in (1, 2, 3):
            for names in combinations(LABELS, n):
                with self.subTest(names=names):
                    self.inspect(fixture(names), True)

    def test_exact_match_and_large_input(self):
        sample = fixture()
        sample["request"] = "部門別に費用の計画実績を照合し、差異表、要確認一覧、概況報告を作成してください"
        sample["contract"]["groups"] = ["部門"]
        sample["files"] = dict.fromkeys(FILES, "部門,費用\n" + "A,999999999\n"*1000)
        title = HEADER.replace("月,", "")
        sample["products"] = {
            "comparison.csv": title + "A,999999999000,999999999000,0,両方\n",
            "review.csv": "順位," + title,
            "brief.txt": ("費用の計画実績照合\n集計単位 部門\n計画合計 999999999000\n実績合計 999999999000\n"
                          "差異合計 0\n照合対象 1組（両方 1、計画のみ 0、実績のみ 0）\n要確認 0組\n最初の確認対象 なし\n"),
        }
        self.inspect(sample, True)
        sample["files"]["actual.csv"] += "A,0\n"
        self.inspect(sample, False)

    def test_changed_claims(self):
        for name, old, replacement in (
                ("comparison.csv", "差異,", "金額,"),
                ("comparison.csv", "A,01,10", "A,1,10"),
                ("comparison.csv", ",10,", ",010,"),
                ("comparison.csv", "0,0,0,計画のみ", "0,0,0,両方"),
                ("comparison.csv", "A,1,4,4,0,両方\n", ""),
                ("comparison.csv", "A,1,4,4,0,両方", "A,1,4,4,0,両方\nA,1,4,4,0,両方"),
                ("comparison.csv", "A,01,", '"A",01,'),
                ("review.csv", "3,B,1,0,0,0,計画のみ\n", ""),
                ("review.csv", "5,D", "4,D"),
                ("review.csv", "6,3,両方", "6,-3,両方"),
                ("review.csv", '1,"C,工",1,5,0,-5,計画のみ\n2,E,1,0,5,5,実績のみ',
                 '1,E,1,0,5,5,実績のみ\n2,"C,工",1,5,0,-5,計画のみ'),
                ("review.csv", "3,B,1,0,0,0,計画のみ\n4,A,01,10,1,-9,両方",
                 "3,A,01,10,1,-9,両方\n4,B,1,0,0,0,計画のみ")):
            with self.subTest(name=name, old=old):
                row = fixture([name])
                self.assertIn(old, GOODS[name])
                row["products"][name] = GOODS[name].replace(old, replacement)
                self.inspect(row, False)
        for i in range(8):
            row = fixture(["brief.txt"])
            lines = row["products"]["brief.txt"].splitlines(keepends=True)
            lines[i] = lines[i].replace("\n", "0\n")
            row["products"]["brief.txt"] = "".join(lines)
            with self.subTest(line=i):
                self.inspect(row, False)

    def test_order_or_source_drift(self):
        sample = fixture()
        for index, change in enumerate((
                lambda s: s["contract"]["groups"].reverse(),
                lambda s: s["contract"].update(plan="actual.csv"),
                lambda s: s["contract"].update(extra=1),
                lambda s: s.update(request=s["request"].replace("要確認一覧、", "")),
                lambda s: s.update(request=s["request"].replace("差異表", "差異表、差異表")),
                lambda s: s.update(request=s["request"].replace("月別", "年別")),
                lambda s: s["products"].pop("review.csv"),
                lambda s: s["products"].update(unrequested="extra"),
                lambda s: s["files"].update(extra="extra"),
                lambda s: s["files"].update({"plan.csv": FILES["plan.csv"].replace("備考", "費用")}),
                lambda s: s["files"].update({"plan.csv": FILES["plan.csv"].replace("新", "=formula")}),
                lambda s: s["files"].update({"actual.csv": FILES["actual.csv"].replace("6,", "６,")}),
                lambda s: s["files"].update({"actual.csv": FILES["actual.csv"].replace("6,", "5,")}))):
            with self.subTest(index=index):
                row = deepcopy(sample)
                change(row)
                self.inspect(row, False)
