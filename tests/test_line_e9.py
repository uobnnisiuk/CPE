"""Installation and work-boundary probes. All replies are injected, never scored."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cpe.generative import plugins, runtime, verify
from cpe.generative.__main__ import installation
from cpe.generative.llama import Local, PROFILE, approved
from cpe.plant import Halt, Plant, audit, decode, read, version
from test_graph_e6 import Inject
from test_plugins_e7 import FIRST, GOOD

CASE = Path(__file__).resolve().parents[1]/"examples/e6/pilot.json"


class Line(unittest.TestCase):
    def test_only_qualified_revisions(self):
        self.assertEqual(installation("default", CASE)[0].profile, PROFILE)
        for key in ("legacy", "q4km", "q40", "q40-long"):
            model, choice = installation(key+"/compact", CASE)
            profile = model.profile
            self.assertEqual(approved(profile), profile)
            profile["settings"]["top_k"] += 1
            self.assertNotEqual(profile, model.profile)
            with self.assertRaises(Halt):
                approved(profile)
            with self.assertRaises(Halt):
                approved(dict(model.profile, server_sha256="changed"))
        for text in ("other/whole", "q40", "q4km/unknown", "legacy/compact/x"):
            with self.assertRaises(Halt):
                installation(text, CASE)

    def test_no_equipment_substitution(self):
        with patch.dict("os.environ", E9_MODEL=str(CASE), E4_SERVER=str(CASE)), \
                patch("cpe.generative.llama.subprocess.Popen") as start:
            with self.assertRaises(Halt):
                with Local("q4km"):
                    self.fail("unqualified")
            start.assert_not_called()
        for method in ("sample", "guide", "field"):
            with self.assertRaises(Halt):
                plugins.manifest(plugins.Selection(harness="compact", optimizer=method))

    def test_compact_repair_and_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Plant(Path(tmp)/"plant")
            order = decode(read(CASE))
            source = Inject([FIRST, GOOD])
            source.profile = Local("q40").profile
            choice = plugins.Selection(harness="compact")
            row = runtime.submit(root, "pair", order["request"], CASE, source, selection=choice)
            self.assertEqual((row["status"], row["repairs"], row["calls"]), ("Delivered", 1, 2))
            path = root.lookup("pair")
            verify.verify(path, CASE, order["request"])
            events = [decode(line) for line in read(path/"events.jsonl").splitlines()]
            self.assertEqual([e["details"]["device"] for e in events if e["event"] == "Inference"],
                             [source.profile["id"]]*2)
            with self.assertRaises(Halt):
                verify.check(path, runtime.Inputs(CASE), order["request"], PROFILE)
            messages = [e["details"]["message"] for e in events if e["event"] == "Inference"]
            for msg in messages:
                self.assertIn(order["interface"]["spec"], msg["text"])
                self.assertTrue(msg["start"].startswith("def "))
            self.assertIn("incorrect version", messages[-1]["text"])
            self.assertEqual(row["profile"], version(source.profile))
            refused = runtime.submit(root, "reject", order["request"], CASE, Inject([]),
                                     selection=choice, route="partition")
            self.assertEqual((refused["status"], refused["calls"]), ("Blocked", 0))
            self.assertNotIn("permit.json", audit(root.lookup("reject")))

    def test_one_recast_only_on_fixable_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Plant(Path(tmp)/"line")
            query = decode(read(CASE))["request"]
            choice = plugins.Selection(harness="recast")
            for name, replies, status in (("fixed", [FIRST, GOOD], "Delivered"),
                                          ("stall", [FIRST, FIRST], "Exhausted"),
                                          ("fast", [GOOD], "Delivered"),
                                          ("contract", ["    raise ValueError()", GOOD], "Delivered")):
                stats = runtime.submit(root, name, query, CASE, Inject(replies), selection=choice)
                self.assertEqual((stats["status"], stats["calls"]), (status, len(replies)))
                path = root.lookup(name)
                events = list(map(decode, read(path/"events.jsonl").splitlines()))
                prompts = [e["details"]["message"] for e in events if e["event"] == "Inference"]
                actions = [e["details"]["strategy"] for e in events if e["event"] == "Repair"]
                self.assertIn("Implement:", prompts[0]["text"])
                if name in ("fixed", "stall"):
                    self.assertEqual(actions, ["recast"])
                    self.assertNotIn(FIRST, prompts[1]["text"])
                    self.assertEqual(prompts[0]["start"], prompts[1]["start"])
                    self.assertIn("Examples (arguments -> result)", prompts[1]["text"])
                else:
                    self.assertNotIn("recast", actions)
                self.assertEqual((path/"permit.json").exists(), status == "Delivered")

    def test_changed_during_model_startup_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Plant(Path(tmp)/"line")
            query = decode(read(CASE))["request"]
            row = runtime.submit(root, "stale", query, CASE, Inject([]), route="single",
                                 expected_attachment="previously selected version")
            self.assertEqual((row["status"], row["calls"]), ("Blocked", 0))
            self.assertEqual(row["reason"], "attachment changed before intake")
            self.assertNotIn("permit.json", audit(root.lookup("stale")))

    def test_long_allocation_is_pinned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Plant(Path(tmp)/"line")
            query = decode(read(CASE))["request"]
            source = Inject([GOOD])
            source.profile = Local("q40-long").profile
            with patch.object(source, "generate", wraps=source.generate) as call:
                row = runtime.submit(root, "long", query, CASE, source)
                self.assertEqual(row["status"], "Delivered")
                self.assertEqual(call.call_args.args[1::2], (780, 70))
            verify.verify(root.lookup("long"), CASE, query)
            source.profile["service"]["generation"] = 781
            with self.assertRaises(Halt):
                approved(source.profile)
