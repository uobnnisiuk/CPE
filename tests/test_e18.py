"""Integration and supervision controls for a multi-purpose order."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from cpe.orders import engine, runtime
from cpe.plant import Plant, audit, decode, read
from test_orders import zipped

ORDER = "地区別に件数の計画実績を照合し、時間の上限3、6で調査対象の差異絶対値の合計を最大化する選定案を作成してください。"
DATA = {"plan.csv": "地区,件数\n西,70\n東,20\n東,5\n",
        "actual.csv": "件数,地区\n40,東\n63,西\n0,北\n",
        "effort.csv": "地区,時間\n東,5\n北,1\n西,2\n"}


class Handoff(unittest.TestCase):
    def setUp(self):
        area = TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.src = Path(area.name)/"triplet.zip"
        self.plant = Plant(Path(area.name)/"plant")

    def order(self, name, data=DATA, request=ORDER, denied=False, **kw):
        self.src.write_bytes(zipped(data))
        stats = runtime.submit(self.plant, name, request, self.src, controls=engine.Controls(**kw))
        path = self.plant.lookup(name)
        manifest = audit(path)
        if denied:
            self.assertEqual(stats["status"], "Blocked", stats)
            self.assertFalse(manifest.keys() & {"delivery.zip", "permit.json", "gate.json"})
        else:
            self.assertEqual(stats["status"], "Delivered", stats)
            self.assertEqual(runtime.verify(path, self.src, request)["package"], manifest["delivery.zip"])
        return path

    def test_release_and_identical_ancestry_both_orders(self):
        results = []
        for choose in (min, max):
            path = self.order(choose.__name__, choose_ready=choose)
            results.append(read(path/"delivery.zip"))
            with ZipFile(path/"delivery.zip") as z:
                self.assertEqual(len(z.namelist()), 6)
                self.assertIn("北,0,0,0,実績のみ", z.read("review.csv").decode())
                self.assertIn("6,1,5,1,15,8", z.read("scenarios.csv").decode())
            lineage = decode(read(path/"g3.json"))["lineage"]
            self.assertEqual({n for n, row in lineage.items() if "joined" in row["parents"]},
                             {"candidates", "comparison.csv", "brief.txt", "exceptions"})
            for k in ("candidates", "exceptions", "brief.txt", "comparison.csv"):
                self.assertEqual(lineage[k]["parents"]["joined"], lineage["joined"]["output"])
        self.assertEqual(*results)

    def test_missing_unused_or_duplicate_effort(self):
        for i, effort in enumerate(("東,1\n西,1\n", "東,1\n西,1\n北,0\n", "東,1\n西,1\n南,1\n",
                                    "東,1\n西,1\n北,2\n東,3\n", "東,1\n西,1\n北,3\n南,2\n")):
            self.order("fail"+str(i), {**DATA, "effort.csv": "地区,時間\n"+effort}, denied=True)
        self.order("missing", {k:v for k,v in DATA.items() if k != "effort.csv"}, denied=True)
        self.order("without", offline=frozenset(["bind_effort-v1"]), denied=True)

    def test_unapproved_edge_and_input_rebinding(self):
        def corrupt(contract):
            steps = engine.graph(contract)
            steps["candidates"]["deps"][0] = "exceptions"
            return steps
        self.order("subset", design=corrupt, denied=True)
        with patch.dict(engine.TOOLS, bind_effort=("L1", lambda *_: [["x", 1, 75]])):
            path = self.order("defect", denied=True)
        proof = decode(read(path/"evidence.json"))
        for k in ("result", "properties"):
            self.assertEqual(proof[k]["verdict"], "Fail")

    def test_semantic_collision_and_bridge_header(self):
        bad = {**DATA, "effort.csv": DATA["effort.csv"].replace("時間", "差異絶対値")}
        self.order("reserved", data=bad, request=ORDER.replace("時間", "差異絶対値"), denied=True)
        order = "照合キーを候補に、時間の上限1で差異絶対値の合計を最大化する選定案を作成してください"
        self.order("relay", data={"relay.csv": "照合キー,時間,差異絶対値\nA,1,7\n"}, request=order)
        self.order("leading", data={"x.csv": "ー,時間,差異絶対値\nA,1,7\n"},
                   request=order.replace("照合キー", "ー"), denied=True)

    def test_wide_outputs_still_require_release_budget(self):
        keys = ["字"*98+f"{n:02x}"+","+"名"*100 for n in range(128)]
        data = {name: "地区,種類,件数\n"+"".join(k+",1\n" for k in part)
                for name, part in (("plan.csv", keys[:64]), ("actual.csv", keys[64:]))}
        data["effort.csv"] = "地区,種類,時間\n"+"".join(k+",1\n" for k in keys)
        order = ORDER.replace("地区別", "地区、種類別").replace("3、6", "128、129、130、131、132")
        path = self.order("oversize", data, order, denied=True)
        self.assertEqual(decode(read(path/"summary.json"))["reason"], "product size")
