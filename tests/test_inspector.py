"""Known answers and isolated mutations for the independent acceptance instrument."""

import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

from cpe.inspector import inspect


def example():
    a = dict(id="P01", title="制御", detail="停止時の挙動", minutes=5)
    b = dict(id="P02", title="試験", detail="未検査を拒否", minutes=1)
    c = dict(id="P03", title="再試行", detail="上限", minutes=5)
    d = dict(id="P04", title="停止", detail="確認", minutes=9)
    return dict(
        order=dict(batch="pilot", tickets=copy.deepcopy([a, b, c, d])),
        gold=dict(P01="control", P02="quality", P03="control", P04="control"),
        product=dict(batch="pilot", queues=[
            dict(team="control", minutes=19, tickets=[d, a, c]),
            dict(team="quality", minutes=1, tickets=[b]),
            dict(team="release", minutes=0, tickets=[]),
        ]),
    )


class InspectorTests(unittest.TestCase):
    def run_device(self, raw):
        script = Path(__file__).resolve().parents[1] / "cpe" / "inspector.py"
        run = subprocess.run([sys.executable, "-I", "-B", str(script)], input=raw,
                             capture_output=True, check=True, timeout=5)
        return json.loads(run.stdout)

    def test_wire(self):
        good = example()
        before = copy.deepcopy(good)
        self.assertEqual(inspect(**good), dict(verdict="Pass", checked=4, errors=[]))
        self.assertEqual(good, before)
        raw = json.dumps(good, ensure_ascii=False).encode()
        self.assertEqual(self.run_device(raw), inspect(**good))
        bad = raw.replace(b'"gold":', b'"gold": {}, "gold":')
        for blob in (bad, b'{}', b'not json', b'\xff'):
            self.assertEqual(self.run_device(blob)["verdict"], "Inconclusive")
        good["product"]["queues"][2]["minutes"] = 1
        self.assertEqual(self.run_device(json.dumps(good).encode())["verdict"], "Fail")

    def test_defective_products(self):
        for fault in ("wrong team", "copy", "lost", "id", "title", "detail", "float",
                      "bool", "wrong total", "float total", "bool total", "queue count",
                      "queue order", "tie", "time", "batch", "extra", "queue extra",
                      "ticket extra", "null", "row type", "queue type"):
            with self.subTest(fault=fault):
                case = example()
                product = case["product"]
                queues = product["queues"]
                rows = queues[0]["tickets"]
                one = queues[1]["tickets"][0]
                match fault:
                    case "wrong team":
                        queues[2].update(minutes=1, tickets=[one])
                        queues[1].update(minutes=0, tickets=[])
                    case "copy":
                        rows[2] = rows[1].copy()
                    case "lost":
                        queues[1].update(minutes=0, tickets=[])
                    case "id" | "title" | "detail":
                        rows[0][fault] = "Z99"
                    case "float":
                        one["minutes"] = 1.0
                    case "bool":
                        one["minutes"] = True
                    case "wrong total":
                        queues[0]["minutes"] += 1
                    case "float total":
                        queues[0]["minutes"] = 19.0
                    case "bool total":
                        queues[2]["minutes"] = False
                    case "queue count":
                        queues.pop()
                    case "queue order":
                        queues.reverse()
                    case "tie":
                        rows[1], rows[2] = rows[2], rows[1]
                    case "time":
                        rows[0], rows[1] = rows[1], rows[0]
                    case "batch":
                        product["batch"] = "other"
                    case "extra":
                        product["additional"] = 1
                    case "queue extra":
                        queues[1]["additional"] = 1
                    case "ticket extra":
                        one["additional"] = 1
                    case "null":
                        case["product"] = None
                    case "row type":
                        rows[0] = []
                    case "queue type":
                        queues[1] = "malformed"
                result = inspect(**case)
                self.assertEqual(result["verdict"], "Fail")
                self.assertTrue(result["errors"])

    def test_unusable_reference(self):
        for section, field, bad in (
            ("gold", "P01", "other"), ("gold", "X00", "control"),
            ("order", "batch", "a\n"), ("order", "batch", "a" * 33),
            ("order", "tickets", []), ("order", "tickets", [{}] * 51),
            ("order", "extra", True), ("ticket", "id", "P02"),
            ("ticket", "title", " "), ("ticket", "detail", "x" * 201),
            ("ticket", "detail", "a\nb"), ("ticket", "minutes", False),
            ("ticket", "minutes", 0), ("ticket", "minutes", 481),
        ):
            with self.subTest(section=section, field=field, value=bad):
                case = example()
                target = case["order"]["tickets"][0] if section == "ticket" else case[section]
                target[field] = bad
                self.assertEqual(inspect(**case)["verdict"], "Inconclusive")
        case = example()
        del case["gold"]["P01"]
        self.assertEqual(inspect(**case)["verdict"], "Inconclusive")
