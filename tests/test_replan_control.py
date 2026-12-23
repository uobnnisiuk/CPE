"""Injected L3 proposals. No production scores and no private examples."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cpe.generative import equipment, plugins, relations, runtime, synthesis, verify
from cpe.generative.llama import Local
from cpe.plant import Halt, Plant, audit, decode, encode, read, version
from test_graph_e6 import Inject


PILOT = Path(__file__).resolve().parents[1]/"examples/e6/pilot.json"
TERMS = dict(size="count(values)", negative="count(lt(values,0))", total="sum(values)")
WRONG = dict(TERMS, total="min(values)")
# The public pilot admits more than one total. Index zero tests control, not semantic accuracy.
CHOOSE = dict(total=0)


class ReplanControl(unittest.TestCase):
    def setUp(self):
        area = TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.plant = Plant(self.root)
        self.order = decode(read(PILOT))
        self.source = self.root/"order.json"

    def events(self, kind):
        return [e for e in self.rows if e["event"] == kind]

    def submit(self, proposals, delivered=False, name="sample"):
        self.source.write_bytes(encode(self.order))
        model = Inject(proposals)
        model.profile = Local("q40").profile
        request = self.order["request"]
        stats = runtime.submit(self.plant, name, request, self.source, model,
                               selection=plugins.Selection(harness="replan"))
        self.path = self.plant.lookup(name)
        files = audit(self.path)
        self.rows = [decode(row) for row in read(self.path/"events.jsonl").splitlines()]
        self.assertIn(stats["status"], ("Delivered",) if delivered else ("Blocked", "Exhausted"), stats)
        for file in ("gate.json", "permit.json", "delivery.zip"):
            self.assertEqual(file in files, delivered)
        self.assertEqual(len(self.events("Permitted")), int(delivered))
        self.assertEqual(stats["calls"], stats["plan_calls"])
        self.assertTrue(all(e["to"] == "L3" for e in self.events("Inference")))
        if delivered:
            verify.verify(self.path, self.source, request)
        else:
            self.assertTrue(self.events("interlock"))
        return stats

    def test_success_needs_no_replan(self):
        stats = self.submit([TERMS], True)
        self.assertEqual((stats["calls"], stats["tools"], len(self.events("dispatch"))), (1, 2, 1))

    def test_structural_reject_has_no_executable_parent(self):
        stats = self.submit([{}, dict.fromkeys(TERMS, 0)], True)
        self.assertEqual((stats["calls"], stats["tools"], stats["reused"]), (2, 2, 0))
        only, = self.events("dispatch")
        self.assertGreater(only["seq"], self.events("Inference")[1]["seq"])
        graph, = decode(read(self.path/"g2.json"))["revisions"]
        self.assertIsNone(graph["parent"])

    def test_only_failed_output_replanned(self):
        stats = self.submit([WRONG, CHOOSE], True)
        self.assertEqual((stats["calls"], stats["tools"]), (2, 3))
        before, after = self.events("dispatch")
        observed = self.events("Tested")
        self.assertEqual([(e["to"], e["details"]["result"]["verdict"]) for e in observed],
                         [("L1", "Fail"), ("L1", "Pass"), ("QA", "Pass")])
        second = self.events("Inference")[1]
        self.assertLess(observed[0]["seq"], second["seq"])
        self.assertLess(second["seq"], after["seq"])
        g2 = decode(read(self.path/"g2.json"))
        first, last = g2["revisions"]
        self.assertEqual(g2["active"], version(last))
        for event, graph in ((before, first), (after, last)):
            self.assertEqual((event["sender"], event["to"]), ("L3", "L2"))
            self.assertEqual(event["details"]["plan"], version(graph))
        self.assertEqual(last["parent"], version(first))
        self.assertEqual(first["terms"], WRONG)
        for key in ("size", "negative"):
            self.assertEqual(last["outputs"][key], first["outputs"][key])
            self.assertEqual(last["terms"][key], first["terms"][key])
        self.assertNotEqual(last["outputs"]["total"], first["outputs"]["total"])
        lowered = [e["details"]["node"] for e in self.events("Lowered")]
        common = first["nodes"].keys() & last["nodes"].keys()
        self.assertTrue(common)
        self.assertEqual(len(self.events("Reused")), len(common))
        self.assertEqual(stats["reused"], len(common))
        for key in common:
            self.assertEqual(lowered.count(key), 1)
        retired = first["nodes"].keys() - last["nodes"].keys()
        self.assertIn(first["outputs"]["total"], retired)
        invalidated, = self.events("Invalidated")
        self.assertEqual(invalidated["sender"], "L2")
        self.assertEqual(invalidated["details"], dict(previous=version(first), successor=version(last),
                                                       nodes=sorted(retired), assembly=True))
        states = decode(read(self.path/"instance.json"))["nodes"]
        for key in retired:
            self.assertEqual(states[key], "Invalidated")
        lineage = decode(read(self.path/"g3.json"))["lineage"]
        self.assertEqual(lineage.keys(), last["nodes"].keys())
        self.assertEqual(observed[0]["details"]["target"], version(read(self.path/"first.py").decode()))
        self.assertEqual(observed[1]["details"]["target"], observed[2]["details"]["target"])

    def test_bad_cache_provenance_blocks_reuse(self):
        original = synthesis.execute

        def stale(meter, graph, ref, api, states, cache):
            if graph["parent"]:
                cache[graph["outputs"]["size"]][2]["graph"] = "unrelated"
            return original(meter, graph, ref, api, states, cache)

        with patch.object(synthesis, "execute", stale):
            stats = self.submit([WRONG, CHOOSE])
        self.assertEqual(stats["reason"], "stale intermediate")
        self.assertEqual(len(self.events("dispatch")), 2)
        self.assertFalse(self.events("Inspected"))

    def test_replay_rejects_substituted_choice(self):
        self.submit([WRONG, CHOOSE], True)
        self.events("Inference")[1]["details"]["response"]["text"] = json.dumps({"total": -1})
        (self.path/"events.jsonl").write_text("".join(json.dumps(row)+"\n" for row in self.rows))
        with self.assertRaises(Halt):
            verify.check(self.path, runtime.Inputs(self.source), self.order["request"], Local("q40").profile)

    def test_out_of_scope_or_invalid_selection_cannot_dispatch(self):
        rejected = ({}, dict(total=-1), dict(total=99999), dict(total=False), dict(total="0"),
                    dict(total=0, size=0), dict(total=0, gate="pass"), dict(total="sum(values)"))
        for i, proposal in enumerate(rejected):
            with self.subTest(proposal=proposal):
                stats = self.submit([WRONG, proposal], name="bad"+str(i))
                self.assertEqual(stats["calls"], 2)
                self.assertEqual(len(self.events("dispatch")), 1)
                self.assertFalse(self.events("Inspected"))

    def test_inconclusive_inspection_not_a_design_error(self):
        denial = dict(verdict="Inconclusive", checked=0, errors=["fixture"])
        with patch.object(equipment, "diagnose", return_value=denial):
            stats = self.submit([WRONG])
        self.assertEqual(stats["calls"], 1)

    def test_stop_between_assembly_and_replan(self):
        inspect = equipment.diagnose

        def stop(*args):
            result = inspect(*args)
            # Latch the stop here. Plant.stop() also waits for this very worker.
            with self.plant.lock("boundary"):
                self.plant.stop_file.touch(exist_ok=False)
            return result

        with patch.object(equipment, "diagnose", stop):
            stats = self.submit([WRONG])
        self.assertEqual((stats["calls"], stats["tools"]), (1, 1))

    def test_qa_veto_still_final_after_replan(self):
        # Test-only independent QA case. The real isolated inspector still executes the module.
        inspection = relations.inspection

        def broader(pins):
            functions = inspection(pins)
            functions[0]["tests"].append(dict(args=[[2, 3]], expected=dict(size=2, total=5, negative=0)))
            return functions

        with patch.object(relations, "inspection", broader):
            stats = self.submit([WRONG, CHOOSE])
        self.assertEqual(stats["reason"], "QA denied")
        self.assertEqual(decode(read(self.path/"evidence.json"))["result"]["verdict"], "Fail")
        self.assertEqual(self.events("Tested")[-2]["details"]["result"]["verdict"], "Pass")

    def test_wrong_public_input_type_before_inference(self):
        self.order["interface"]["tests"][0]["args"] = [3]
        stats = self.submit([])
        self.assertEqual((stats["calls"], stats["tools"]), (0, 0))
        self.assertFalse(self.events("dispatch"))
