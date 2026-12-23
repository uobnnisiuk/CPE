"""The shared method may change work, never the accepted order or QA."""
from itertools import combinations
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cpe.orders import engine, runtime, planning
from cpe.orders.intake import resolve
from cpe.orders.profiles import selection
from cpe.plant import Halt, Plant, audit, decode, read
import test_e17 as solo
import test_e18 as joined
from test_orders import zipped


class Scenarios(unittest.TestCase):
    def setUp(self):
        area = TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.src = Path(area.name)/"trials.zip"
        self.plant = Plant(Path(area.name)/"plant")

    def job(self, name, order, files, offline=(), blocked=False):
        self.src.write_bytes(zipped(files))
        controls = engine.Controls(offline=frozenset(offline))
        result = runtime.submit(self.plant, name, order, self.src, controls=controls)
        path = self.plant.lookup(name)
        if blocked:
            self.assertEqual(result["status"], "Blocked", result)
            self.assertFalse(audit(path).keys() & {"delivery.zip", "permit.json", "gate.json"})
            return path
        self.assertEqual(result["status"], "Delivered", result)
        self.assertEqual(runtime.verify(path, self.src, order)["status"], "Verified")
        graph = decode(read(path/"g2.json"))
        return graph["selection"]["selected"], read(path/"delivery.zip")

    def test_both_products_and_availability(self):
        for prefix, order, files in (("s", solo.ORDER, {"x.csv": solo.DATA}),
                                     ("j", joined.ORDER, joined.DATA)):
            common, batch = self.job(prefix, order, files)
            self.assertEqual(common, "shared")
            for op in ("choose-v1", "collect-v1"):
                self.assertEqual(self.job(prefix+op, order, files, [op]), ("shared", batch))
            self.assertEqual(self.job(prefix+"base", order, files, ["frontier-v1"]), ("base", batch))
            self.job(prefix+"none", order, files, ["frontier-v1", "collect-v1"], True)
            self.job(prefix+"qa", order, files, ["properties-v1"], True)

    def test_single_limit_and_budget(self):
        order = solo.ORDER.replace("3、10", "10")
        files = {"x.csv": solo.DATA}
        method, pkg = self.job("single", order, files)
        self.assertEqual(method, "base")
        self.assertEqual(self.job("alt", order, files, ["choose-v1"]), ("shared", pkg))
        c = resolve(order, files)
        for calls, expected in ((18, "base"), (16, "shared")):
            self.assertEqual(planning.select(c, files, {"calls": calls}, 2, lambda *_: True)[0], expected)
        with self.assertRaises(Halt):
            planning.select(c, files, {"calls": 15}, 2, lambda *_: True)

    def test_selection_regret_or_missing_scenario(self):
        for label, bad in (("missing", [[3, []]]), ("greedy", [[3, []], [10, [["A", 6, 10]]]])):
            with patch.dict(engine.TOOLS, frontier=("L1", lambda *_: bad)):
                path = self.job(label, solo.ORDER, {"x.csv": solo.DATA}, blocked=True)
            evidence = decode(read(path/"evidence.json"))
            self.assertEqual((evidence["result"]["verdict"], evidence["properties"]["verdict"]),
                             ("Fail", "Fail"))

    def test_against_subsets(self):
        rng = random.Random(19)
        for _ in range(100):
            rows = [[str(i), rng.randint(1, 8), rng.randint(0, 7)] for i in range(7)]
            subsets = [(-sum(r[2] for r in part), sum(r[1] for r in part), list(part))
                       for width in range(8) for part in combinations(rows, width)]
            bounds = [1, 5, 12, 17, 20]
            self.assertEqual(selection.frontier(rows, bounds),
                             [[cap, min(r for r in subsets if r[1] <= cap)[2]] for cap in bounds])
