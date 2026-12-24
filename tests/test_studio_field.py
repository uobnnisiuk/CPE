"""Synthetic decisions are boundary tests only, never production scores."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cpe.plant import HERE, Halt, read
from cpe.studio import desk, field, packet, tables
from cpe.studio.runtime import EXTENDED
from cpe.generative.llama import Local


ORDER = dict(kind="investigation", request="compare", files={"x.csv":"a,b\nm,2\nn,3\n"})
SAMPLE = dict(status="sensitive", columns=["label", "count"], rows=[["m",2],["n",3],["p",3]])


class Field(unittest.TestCase):
    def test_receipt_and_order(self):
        entry = tables.record(ORDER, "sql", "q", "goal", SAMPLE)
        derived = field.relations(ORDER, entry, entry["ref"])
        card, = derived["columns"]
        self.assertEqual(card["adjacent_differences"], ["0", "1"])
        self.assertEqual(card["descending"], ["row 2 (n) = 3", "row 3 (p) = 3", "row 1 (m) = 2"])
        self.assertEqual(derived["parent"], entry["ref"])
        with self.assertRaises(Halt):
            field.relations(dict(ORDER, request="another"), entry, entry["ref"])
        raw = packet.make("There are 8 and 3 items with a difference of 1.", SAMPLE["columns"], SAMPLE["rows"])
        self.assertEqual(field.unsupported(raw, SAMPLE, derived, ""), ["8"])
        self.assertEqual(field.DEVICE.roles, {"L1"})

    def test_history_and_cold_decisions(self):
        prior = [dict(signals={"invalid": 2}, method="python", selected=False, delivered=False)]
        self.assertEqual(field.choose(ORDER, [], []), "python")
        self.assertEqual(field.choose(ORDER, prior, []), "sql")
        self.assertEqual(field.choose(ORDER, prior, ["sql"]), "python")
        self.assertEqual(field.choose(ORDER, [], ["python"]), "sql")
        self.assertEqual(field.choose(dict(ORDER, files={"x.md":"text"}), [], []), "sql")

    def test_installed_experience_is_sealed_and_not_self_training(self):
        raw = {field.SLOT: read(HERE/field.SLOT)}
        from cpe.plant import decode
        repeated = decode(read(Path("examples/e59/pilot.json")))
        cell = SimpleNamespace(guard=SimpleNamespace(pins=SimpleNamespace(raw=raw)),
                               model=Local("q40"), inference_limits=EXTENDED)
        self.assertFalse(field.memory(cell, repeated))
        self.assertTrue(field.memory(cell, ORDER))
        self.assertFalse(field.memory(cell, dict(ORDER, files={"doc.md":"note"})))
        cell.inference_limits = dict(EXTENDED, seconds=9000)
        with self.assertRaisesRegex(Halt, "unapproved"):
            field.memory(cell, ORDER)
        cell.inference_limits = EXTENDED
        raw[field.SLOT] += b" "
        with self.assertRaisesRegex(Halt, "unapproved"):
            field.memory(cell, ORDER)

    def test_wire_equality_and_order(self):
        sql = "SELECT CASE WHEN count(*) > 0 THEN 1 ELSE '1' END AS v FROM x"
        py = "def trial(data): return [['v'], [1 if data['x'] else '1']]"
        for op, program in [("sql", sql), ("python", py)]:
            self.assertEqual(tables.run(ORDER, op, program)["status"], "inconclusive")
        for source in ("{r['a'] for r in data['x']}", "set(['a'])", "{1, 2}"):
            result = tables.run(ORDER, "python", "def trial(data): return [['x']] + [[v] for v in "+source+"]")
            self.assertEqual(result["status"], "invalid")
        script = "def trial(data): return [['x']] + [[r['a']] for r in data['x']]"
        rows = [tables.run(ORDER, "python", script)["rows"] for _ in range(3)]
        self.assertEqual(rows, [[["m"], ["n"]]]*3)

    def test_earlier_draft_after_a_failed_repair_is_not_deliverable(self):
        def fail(cell, order, ws, *args):
            ws.save("first", {"verdict":"Pass"})
            raise Halt("token budget")
        cell = SimpleNamespace(mode="field", guard=SimpleNamespace(check=lambda: None))
        with patch.object(field, "supervise", fail):
            saved = desk.run(cell, ORDER, None, None, None)
            self.assertEqual(saved["first"], "first")
            self.assertEqual(saved["terminal"], "limit")
            self.assertEqual(saved["interrupted"], "token budget")
            def stop():
                raise Halt("GOV stop")
            cell.guard.check = stop
            with self.assertRaisesRegex(Halt, "GOV stop"):
                desk.run(cell, ORDER, None, None, None)
