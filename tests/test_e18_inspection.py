"""Known controls for the two isolated investigation inspectors."""
import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]/"cpe"/"orders"
FILES = {
    "plan.csv": "地区,個数\nA,3\nC,0\nB,3\nA,4\n",
    "actual.csv": "個数,地区\r\n01,A\r\n9,B\r\n4,D\r\n",
    "effort.csv": '時間,地区,欄\n3,B,x\n1,C,"y,z"\n02,D,y\n3,A,z\n',
}
GOODS = {
    "comparison.csv": ("地区,計画,実績,差異,照合区分\nA,7,1,-6,両方\nB,3,9,6,両方\n"
                       "C,0,0,0,計画のみ\nD,0,4,4,実績のみ\n"),
    "review.csv": ("順位,地区,計画,実績,差異,照合区分\n1,D,0,4,4,実績のみ\n2,C,0,0,0,計画のみ\n"
                   "3,A,7,1,-6,両方\n4,B,3,9,6,両方\n"),
    "brief.txt": ('個数の計画実績照合\n集計単位 地区\n計画合計 10\n実績合計 14\n差異合計 4\n'
                  '照合対象 4組（両方 2、計画のみ 1、実績のみ 1）\n要確認 4組\n'
                  '最初の確認対象 ["D"]（実績のみ、差異 4）\n'),
    "choices.csv": ('上限,候補,消費量,価値\n3,"[""A""]",3,6\n5,"[""A""]",3,6\n5,"[""D""]",2,4\n'
                    '6,"[""A""]",3,6\n6,"[""B""]",3,6\n'),
    "scenarios.csv": ("上限,選定数,消費合計,残枠,価値合計,価値増分\n1,0,0,1,0,0\n3,1,3,0,6,6\n"
                      "5,2,5,0,10,4\n6,2,6,0,12,2\n"),
    "decision.txt": ("差異絶対値の最大化案\n候補 照合キー（4件）／制約 時間\n"
                     "上限 1　選定 0件　消費 0　残枠 1　価値 0（増分 0）\n"
                     "上限 3　選定 1件　消費 3　残枠 0　価値 6（増分 6）\n"
                     "上限 5　選定 2件　消費 5　残枠 0　価値 10（増分 4）\n"
                     "上限 6　選定 2件　消費 6　残枠 0　価値 12（増分 2）\n各上限は独立した提案です。\n"),
}


def sample():
    return dict(request=("添付CSVから、地区別に 個数の計画実績を照合し、時間の上限1、3、5、6で"
                         "調査対象の差異絶対値の合計を最大化する選定案を作成してください。"),
                files=FILES.copy(), products=GOODS.copy(),
                contract=dict(kind="investigation", plan="plan.csv", actual="actual.csv",
                              effort="effort.csv", groups=["地区"], column="個数", cost="時間",
                              limits=[1, 3, 5, 6], products=sorted(GOODS)))


class InvestigationInspection(unittest.TestCase):
    def inspect(self, row, accepted):
        for name in ("inspector.py", "properties.py"):
            with self.subTest(name=name):
                proc = subprocess.run([sys.executable, "-I", "-B", str(ROOT/name)],
                                      input=json.dumps(row).encode(), capture_output=True,
                                      env={}, check=True, timeout=5)
                result = json.loads(proc.stdout)
                if accepted:
                    self.assertEqual(result, dict(verdict="Pass", checked=sorted(GOODS), errors=[]))
                else:
                    self.assertIn(result["verdict"], {"Fail", "Inconclusive"})

    def test_independent_caps_and_missing_zero(self):
        self.inspect(sample(), True)
        for name, old in (("comparison.csv", "0,計画のみ"), ("review.csv", "2,C,0,0,0,計画のみ\n"),
                          ("brief.txt", "要確認 4組"), ("choices.csv", '3,"[""A""]",3,6'),
                          ("scenarios.csv", "1,0,0,1,0,0"), ("decision.txt", "（増分 4）")):
            row = sample()
            self.assertIn(old, row["products"][name])
            row["products"][name] = row["products"][name].replace(old, "")
            self.inspect(row, False)

    def test_compound_and_quoted_keys(self):
        row = sample()
        row["contract"].update(groups=["地区", "月"], limits=[1])
        row["request"] = row["request"].replace("添付CSVから、地区", "地区、月").replace("、3、5、6", "")
        row["files"] = {"plan.csv": '地区,月,個数\n"A,B",01,1\n"A,B",1,5\n',
                        "actual.csv": '月,個数,地区\n1,2,"A,B"\n01,4,"A,B"\n',
                        "effort.csv": '月,地区,時間\n01,"A,B",1\n1,"A,B",1\n'}
        row["products"] = {
            "comparison.csv": '地区,月,計画,実績,差異,照合区分\n"A,B",01,1,4,3,両方\n"A,B",1,5,2,-3,両方\n',
            "review.csv": '順位,地区,月,計画,実績,差異,照合区分\n1,"A,B",01,1,4,3,両方\n2,"A,B",1,5,2,-3,両方\n',
            "brief.txt": ('個数の計画実績照合\n集計単位 地区、月\n計画合計 6\n実績合計 6\n差異合計 0\n'
                          '照合対象 2組（両方 2、計画のみ 0、実績のみ 0）\n要確認 2組\n'
                          '最初の確認対象 ["A,B","01"]（両方、差異 3）\n'),
            "choices.csv": '上限,候補,消費量,価値\n1,"[""A,B"",""01""]",1,3\n',
            "scenarios.csv": "上限,選定数,消費合計,残枠,価値合計,価値増分\n1,1,1,0,3,3\n",
            "decision.txt": ("差異絶対値の最大化案\n候補 照合キー（2件）／制約 時間\n"
                             "上限 1　選定 1件　消費 1　残枠 0　価値 3（増分 3）\n各上限は独立した提案です。\n"),
        }
        self.inspect(row, True)
        row["products"]["choices.csv"] = row["products"]["choices.csv"].replace("01", "1")
        self.inspect(row, False)

    def test_binding_and_effort_cardinality(self):
        effort = FILES["effort.csv"]
        for changed in (effort + "1,C,y\n", effort + "2,Q,y\n", effort.replace('1,C,"y,z"\n', ""),
                        effort.replace("1,C", "1,Q"), effort.replace("1,C", "0,C"),
                        effort.replace("02,D", "03,D").replace("3,B", "2,B"),
                        effort.replace("3,A", "3,B"), effort.replace("1,C", "１,C"),
                        effort.replace("3,A,z", '3,A,z"bad'), effort.replace("欄", "地区")):
            with self.subTest(changed=changed):
                row = sample()
                row["files"]["effort.csv"] = changed
                self.inspect(row, False)
        for change in (dict(plan="actual.csv"), dict(effort="actual.csv"), dict(cost="欄"),
                       dict(limits=[True, 3, 5, 6]), dict(extra=0), dict(groups=["個数"])):
            row = sample()
            row["contract"].update(change)
            self.inspect(row, False)
        row = sample()
        row["request"] = row["request"].replace("1、3", "1、2")
        self.inspect(row, False)
        row = sample()
        row["products"].pop("review.csv")
        row["contract"]["products"] = sorted(row["products"])
        self.inspect(row, False)

    def test_ambiguous_first_key_and_malformed_prose(self):
        row = sample()
        row["files"]["effort.csv"] = FILES["effort.csv"].replace("欄", "添付CSVから")
        self.inspect(row, False)
        row = sample()
        row["products"]["brief.txt"] = {}
        self.inspect(row, False)

    def test_feasible_self_consistent_but_inferior(self):
        row = sample()
        p = row["products"]
        p["choices.csv"] = p["choices.csv"].replace('6,"[""B""]",3,6', '6,"[""D""]",2,4')
        p["scenarios.csv"] = p["scenarios.csv"].replace("6,2,6,0,12,2", "6,2,5,1,10,0")
        p["decision.txt"] = p["decision.txt"].replace("消費 6　残枠 0　価値 12（増分 2）", "消費 5　残枠 1　価値 10（増分 0）")
        self.inspect(row, False)
