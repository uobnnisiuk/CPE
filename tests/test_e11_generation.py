"""Controlled examples for decoder authority and feedback. No performance claims."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cpe.generative import llama, plugins, runtime, software, verify
from cpe.generative.__main__ import installation
from cpe.plant import Halt, Plant, decode, read
from test_graph_e6 import Inject

ORDER = Path(__file__).resolve().parents[1]/"examples/e6/pilot.json"


class Decoding(unittest.TestCase):
    def test_policy(self):
        for harness in ("plain", "example"):
            _, choice = installation("q40/"+harness, ORDER)
            self.assertEqual(choice, plugins.Selection(harness=harness))
            with self.assertRaises(Halt):
                plugins.manifest(plugins.Selection(harness=harness, optimizer="guide"))
            with TemporaryDirectory() as tmp:
                r = runtime.submit(Plant(Path(tmp)), "one", decode(read(ORDER))["request"],
                                   ORDER, Inject([]), route="partition", selection=choice)
                self.assertEqual((r["status"], r["calls"]), ("Blocked", 0))
        with self.assertRaises(Halt):
            installation("q40/flow", ORDER)

    def test_no_arbitrary_grammar(self):
        model = llama.Local("q40")
        msg = dict(format="python", text="task", constraint="plain-v1", grammar="injected")
        reply = dict(content="pass", model=model.profile["id"], tokens_evaluated=1, tokens_predicted=2)
        with patch.object(model, "http", return_value=reply) as call:
            model.generate(msg, 10, 1, 1)
            self.assertEqual(call.call_args.args[1]["grammar"], "root ::= [^#]*")
            for bad in (dict(msg, constraint="external"), dict(msg, format="json")):
                with self.assertRaises(Halt):
                    model.generate(bad, 10, 1, 1)
            self.assertEqual(call.call_count, 1)

    def test_diagnostics(self):
        spec = dict(tests=[dict(expected={"x": 1})])
        for cell in [dict(case=False, key="x"), dict(case=0, key="x"), dict(case=1, key="y")]:
            with self.assertRaises(Halt):
                software.differences(dict(cells=[dict(cell, actual="0", **{"pass": False})]), spec)

    def test_repair_with_fresh_or_retained_source(self):
        request = decode(read(ORDER))["request"]
        for key in ("plain", "example"):
            with self.subTest(key=key), TemporaryDirectory() as tmp:
                plant = Plant(Path(tmp))
                draft = "    return dict(size=len(values), total=999, negative=sum(x<0 for x in values))"
                model = Inject([draft, draft.replace("999", "sum(values)")])
                model.profile = llama.Local("q40").profile
                result = runtime.submit(plant, "item", request, ORDER, model,
                                        selection=plugins.Selection(harness=key))
                self.assertEqual((result["status"], result["repairs"]), ("Delivered", 1))
                path = plant.lookup("item")
                self.assertEqual(verify.verify(path, ORDER, request)["status"], "Verified")
                events = map(decode, read(path/"events.jsonl").splitlines())
                first, repair = [e["details"]["message"] for e in events if e["event"] == "Inference"]
                self.assertEqual(first["constraint"], repair["constraint"])
                self.assertIn('"field":"total"', repair["text"])
                self.assertNotIn('"field":"size"', repair["text"])
                self.assertEqual(draft in repair["text"], key == "plain")
