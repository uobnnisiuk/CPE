"""No use of the independent owner or blind fixtures."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cpe.generative import clarify, hypotheses, plugins, runtime, verify
from cpe.generative.llama import Local
from cpe.plant import Halt, Plant, decode, encode, read
from test_graph_e6 import Inject
from test_synthesis import ORDER, TERMS


class Clarification(unittest.TestCase):
    def setUp(self):
        self.order = decode(read(ORDER))
        self.pool = [[[0]], [[2, 3]], [[-2, 8, 0]]]
        self.q = clarify.issue(self.order, self.pool, "active")
        self.answer = dict(args=self.q["args"], expected=dict(size=1, total=8971357, negative=0))

    def test_scope(self):
        self.assertEqual(self.q["scores"][self.q["index"]], max(self.q["scores"]))
        passive = clarify.issue(self.order, self.pool, "passive")
        self.assertEqual(passive["index"], 0)
        final, method, dropped = clarify.finalize(self.order, self.pool, self.q, self.answer)
        self.assertEqual(method, "clean")
        self.assertGreater(dropped, 0)
        self.assertEqual(final["interface"]["tests"][:-1], self.order["interface"]["tests"])
        with self.assertRaises(Halt):
            clarify.finalize(self.order, self.pool, dict(self.q, scores=[]), self.answer)
        with self.assertRaises(Halt):
            clarify.finalize(self.order, self.pool, self.q, dict(self.answer, args=[[0, 0, 0]]))
        for pool in ([], [[[]]], [[[False]]], [[[1001]]], [[[1]*33]], [[[3]], [[3]]]):
            with self.assertRaises(Halt):
                clarify.issue(self.order, pool, "active")

    def test_answer_binding(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, reply = root/"pool.json", root/"reply.json"
            src.write_bytes(encode(self.pool))
            plant = Plant(root)
            clarify.prepare(plant, "q", ORDER, src, "active")
            reply.write_bytes(encode(dict(question="wrong", answer=self.answer)))
            with self.assertRaises(Halt):
                clarify.prepare(plant, "q", ORDER, src, "active", reply=reply)
            self.assertFalse((root/"orders/q.json").exists())

    def test_menu(self):
        with TemporaryDirectory() as tmp:
            plant = Plant(Path(tmp))
            api = self.order["interface"]
            options = hypotheses.search(api, list(api["fields"]), {})["options"]
            choices = {k: options[k].index(term) if term in options[k] else 0 for k, term in TERMS.items()}
            model = Inject([choices])
            model.profile = Local("q40").profile
            row = runtime.submit(plant, "query", self.order["request"], ORDER, model,
                                 selection=plugins.Selection(harness="menu"), spent_ns=1000)
            self.assertEqual(row["status"], "Delivered", row)
            verify.verify(plant.lookup("query"), ORDER, self.order["request"])
            for spent in (-1, 100*10**9):
                with self.assertRaises(Halt):
                    runtime.submit(plant, "late", self.order["request"], ORDER, model, spent_ns=spent)
