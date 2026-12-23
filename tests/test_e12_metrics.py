"""Synthetic requests only. Keep both real inspectors and the release boundary."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from cpe import equipment
from cpe.orders import engine, planning, runtime
from cpe.orders.intake import resolve
from cpe.plant import Halt, Plant, audit, decode, read


SOURCE = ('地域,期,属性,数量\n'
          '西,3,blue,0\n東,9,1,5\n西,3,blue,00\n'
          '東,10,"a,b",7\n東,9,01,09\n東,9,1,9\n')
HEADER = "地域,期,件数,属性の種類数,数量の合計,数量の最小値,数量の最大値,数量の最大値の件数"
REQUEST = ("添付CSVから、地域、期別に 件数、属性の種類数、数量の合計、"
           "数量の最小値、数量の最大値、数量の最大値の件数を集計してください。")
EXPECTED = HEADER + "\n東,10,1,1,7,7,7,1\n東,9,3,2,23,5,9,2\n西,3,2,1,0,0,0,2\n"
FILES = {"source.csv": SOURCE}


class MetricsTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.plant = Plant(Path(tmp.name) / "plant")
        self.source = Path(tmp.name) / "source.csv"
        self.source.write_text(SOURCE, encoding="utf-8")
        # No learned equipment needed to test the deterministic production line.
        def advice(actor, text):
            return dict(label={"L4": "fund", "L3": "serial"}[actor], known=3, margin=2)
        for cls in (equipment.Classifier, equipment.IndexedClassifier):
            handle = patch.object(cls, "predict", staticmethod(advice))
            handle.start()
            self.addCleanup(handle.stop)

    def order(self, request=REQUEST, name="job", *, expected="Delivered"):
        stats = runtime.submit(self.plant, name, request, self.source)
        path = self.plant.lookup(name)
        self.assertEqual(stats["status"], expected, stats)
        files = audit(path)
        for item in ("delivery.zip", "permit.json", "gate.json"):
            self.assertEqual(item in files, expected == "Delivered", item)
        return path

    def test_two_keys_tied_maximum_and_provenance(self):
        path = self.order()
        with ZipFile(path / "delivery.zip") as package:
            self.assertEqual(package.namelist(), ["metrics.csv"])
            self.assertEqual(package.read("metrics.csv").decode(), EXPECTED)
        g1, g2, g3 = [decode(read(path / (g + ".json"))) for g in ("g1", "g2", "g3")]
        self.assertEqual(g1["ac"]["schema"], HEADER.split(","))
        nodes = ["measure" + str(i) for i in range(6)]
        self.assertEqual(g2["steps"]["metrics.csv"]["deps"], nodes)
        for n in nodes:
            self.assertEqual(g3["lineage"][n]["parents"], {"table": g3["lineage"]["table"]["output"]})
        self.assertEqual(runtime.verify(path, self.source, REQUEST)["status"], "Verified")
        with self.assertRaises(Halt):
            runtime.verify(path, self.source, REQUEST.replace("地域、期", "期、地域"))
        self.source.write_text(SOURCE.replace("09", "08"), encoding="utf-8")
        with self.assertRaises(Halt):
            runtime.verify(path, self.source, REQUEST)

    def test_single_sum_dispatch_remains_unchanged(self):
        request = "地域別に数量の合計を集計してください。"
        path = self.order(request)
        self.assertEqual(decode(read(path / "g1.json"))["contract"]["kind"], "group_sum")
        with ZipFile(path / "delivery.zip") as package:
            self.assertEqual(package.namelist(), ["totals.csv"])
            self.assertEqual(package.read("totals.csv").decode(), "地域,total\n東,30\n西,0\n")
        self.assertEqual(runtime.verify(path, self.source, request)["status"], "Verified")

    def test_single_measure_and_quoted_key(self):
        path = self.order("属性別に件数を集計してください")
        with ZipFile(path / "delivery.zip") as package:
            self.assertEqual(package.read("metrics.csv").decode(),
                             '属性,件数\n01,1\n1,2\n"a,b",1\nblue,2\n')

    def test_unsupported_or_ambiguous_inputs(self):
        for request in (
            REQUEST + "メールで送信", REQUEST.replace("件数、", "件数、件数、"),
            REQUEST.replace("属性の種類数", "属性の中央値"),
            REQUEST.replace("数量の合計", "不明の合計"),
            REQUEST.replace("地域、期", "地域、地域"),
            REQUEST.replace("地域、期", "地域、期、属性"),
            REQUEST.replace("件数、", "地域の種類数、期の種類数、数量の種類数、件数、"),
            REQUEST.replace("別に", "別に別に"),
        ):
            with self.subTest(request=request), self.assertRaises(Halt):
                resolve(request, FILES)
        for index, text in enumerate((
            "地域,期,属性,数量\n", SOURCE.replace("09", "1234567890"),
            SOURCE.replace("09", "９"), SOURCE.replace("09", "1.5"),
            SOURCE.replace("blue", "=1"), SOURCE.replace("属性,数量", "属性,属性"),
            SOURCE + "東,2,red,3\n" * 995,
        )):
            self.source.write_text(text, encoding="utf-8")
            with self.subTest(index=index):
                self.order(name=f"bad{index}", expected="Blocked")

    def test_plan_drift_and_authority(self):
        c = resolve(REQUEST, FILES)
        objective = dict(calls=256, workers=1, attempts=2)
        for mutate in (
            lambda s: s["metrics.csv"]["deps"].reverse(),
            lambda s: s["measure0"]["fields"][-1].update(op="max", column="数量"),
            lambda s: s["measure1"].update(deps=["measure1"]),
            lambda s: s["measure1"].update(device="verify"),
            lambda s: s.pop("qa"),
            lambda s: s["qa"].update(deps=["table"]),
        ):
            graph = planning.graph(c)
            mutate(graph)
            with self.assertRaises(Halt):
                planning.validate(c, graph, objective, 2, lambda *_: True)
        with self.assertRaises(Halt):
            planning.validate(c, planning.graph(c), objective, 2, lambda _, op: op != "properties")

    def test_reference_checks_original_request(self):
        c = resolve(REQUEST, FILES)
        for mutate in (lambda b: b["groups"].reverse(),
                       lambda b: b["metrics"][-1].update(op="max"),
                       lambda b: b["metrics"][1].update(column="地域"),
                       lambda b: b["metrics"].pop()):
            drift = deepcopy(c)
            mutate(drift)
            result = engine.independent(dict(request=REQUEST, files=FILES, contract=drift,
                                             products={"metrics.csv": EXPECTED}))
            self.assertEqual(result["verdict"], "Inconclusive")

    def test_each_metric_or_key_mutation_detected_twice(self):
        c = resolve(REQUEST, FILES)
        original = "東,9,3,2,23,5,9,2"
        for i in range(8):
            cells = original.split(",")
            cells[i] = "1"
            candidate = EXPECTED.replace(original, ",".join(cells))
            payload = dict(request=REQUEST, files=FILES, contract=c, products={"metrics.csv": candidate})
            for inspect in (engine.independent, engine.predicates):
                with self.subTest(column=i, inspector=inspect.__name__):
                    self.assertEqual(inspect(payload)["verdict"], "Fail")

    def test_lost_ties_blocked_before_release(self):
        wrong = EXPECTED.replace("東,9,3,2,23,5,9,2", "東,9,3,2,23,5,9,1")
        with patch.dict(engine.TOOLS, combine=("L1", lambda *_: wrong)):
            path = self.order(expected="Blocked")
        proof = decode(read(path / "evidence.json"))
        for field in ("result", "properties"):
            self.assertEqual(proof[field]["verdict"], "Fail")
