"""Synthetic E41 control tests. Only the L0 model endpoint is scripted."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cpe.generative.llama import Local
from cpe.plant import Guard, Halt, Ledger, Plant, audit, decode, digest, encode, read, save_new, version
from cpe.playbook import runtime


ORDER = dict(
    contract="playbook/1", request="Prepare an incoming request for local or remote delivery.",
    initial=["request"], handoff=["ready"], budget=2,
    actions=[
        dict(id="close", needs=["request"], adds=["ready"], drops=["request"], cost=1),
        dict(id="hold", needs=["request"], adds=["ready"], drops=[], cost=1),
        dict(id="file", needs=["ready"], adds=["saved"], drops=[], cost=1),
        dict(id="send", needs=["ready", "online", "request"], adds=["sent"], drops=[], cost=1)],
    cases=[dict(id="paper", signal=[], goal=["saved"], avoid=["sent"]),
           dict(id="wire", signal=["online"], goal=["sent"], avoid=["saved"])])
SOURCE = encode(ORDER)
GOOD = dict(prep=["hold"], paper=["file"], wire=["send"])


class PlaybookControl(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.job = self.root/"runs/job"
        self.requests = []
        self.enterContext(patch.object(Local, "__enter__", lambda model: model))
        self.enterContext(patch.object(Local, "__exit__", lambda *_: None))
        self.count = self.enterContext(patch.object(Local, "count", return_value=100))

    def exercise(self, *answers, mode="adaptive", root=None, raw=SOURCE):
        replies = iter(answers)

        def generate(model, message, limit, seed, timeout):
            self.requests.append(message)
            reply = next(replies)
            if isinstance(reply, Exception):
                raise reply
            if callable(reply):
                reply = reply()
            return dict(text=encode(reply).decode(), input=100, output=20, seed=seed,
                        prompt=version(model.prompt(message)))

        root = root or self.root
        with patch.object(Local, "generate", generate):
            stats = runtime.produce(root, raw, mode)
            self.assertEqual(stats, runtime.verify(root, raw, mode))
        self.assertEqual(stats["calls"], len(answers))
        return stats

    def row(self, name):
        return decode(read(self.job/(name+".json")))

    def assert_no_publication(self, path):
        self.assertFalse({"policy.json", "gate.json", "permit.json"} & {p.name for p in path.iterdir()})

    def test_adaptive_repairs_only_the_failed_branch_and_replays_qa(self):
        first = dict(GOOD, wire=[])
        stats = self.exercise(first, {"wire": ["send"]})
        self.assertEqual((stats["status"], stats["repairs"], stats["reused"]), ("Delivered", 1, 2))
        self.assertEqual(self.requests[1]["schema"]["required"], ["wire"])
        self.assertNotIn("inspector", self.requests[1]["text"])
        old, new = self.row("g2")["versions"]
        self.assertEqual(new["parent"], version(old))
        self.assertEqual(new["target"], ["wire"])
        latest = self.row("instance")["attempts"][-1]
        self.assertEqual(latest["retained"], ["prep", "paper"])
        self.assertEqual(latest["invalidated"], ["wire"])
        product = self.row("policy")
        self.assertEqual(product, dict(contract="policy/1", order=version(ORDER), prep=GOOD["prep"],
                                       branches=dict(paper=GOOD["paper"], wire=GOOD["wire"])))
        manifest = audit(self.job)
        self.assertEqual(self.row("g3")["product"], manifest["policy.json"])
        self.assertEqual(self.row("evidence")["result"], dict(verdict="Pass", checked=2, errors=[]))
        self.assertEqual(self.row("gate")["evidence"], manifest["evidence.json"])
        self.assertEqual(self.row("permit"), dict(gate=manifest["gate.json"], product=manifest["policy.json"]))
        alternative = self.exercise(first, GOOD, mode="agent", root=self.root/"baseline")
        self.assertEqual(alternative["reused"], 0)
        self.assertEqual(read(self.root/"baseline/runs/job/policy.json"), encode(product))

    def test_reopening_prep_invalidates_even_the_unchanged_passing_branch(self):
        stats = self.exercise(dict(GOOD, prep=["close"]), {"wire": ["send"]}, GOOD)
        self.assertEqual((stats["status"], stats["attempts"], stats["plan_calls"]), ("Delivered", 3, 2))
        versions = self.row("g2")["versions"]
        self.assertEqual([v["strategy"] for v in versions], ["design", "patch", "redesign"])
        before, after = versions[1:]
        self.assertEqual(before["proposed"]["paper"], after["proposed"]["paper"])
        self.assertNotEqual(before["nodes"]["paper"]["pin"], after["nodes"]["paper"]["pin"])
        revised = self.row("instance")["attempts"][-1]
        self.assertEqual(set(revised["invalidated"]), set(GOOD))
        self.assertEqual(revised["retained"], [])
        self.assertEqual(self.row("g3")["attempts"][-1]["graph"], version(after))

    def test_no_branch_simulation_before_handoff_and_no_release_on_exhaustion(self):
        bad = dict(GOOD, prep=[])
        stats = self.exercise(bad, bad, bad)
        self.assertEqual((stats["status"], stats["attempts"]), ("Exhausted", 3))
        for row in self.row("instance")["attempts"]:
            self.assertEqual(row["states"], dict(prep="Rejected", wire="Waiting", paper="Waiting"))
        for row in self.row("g3")["attempts"]:
            self.assertEqual(set(row["results"]), {"prep"})
        self.assert_no_publication(self.job)

    def test_model_cannot_request_authority_or_expand_a_patch(self):
        for i, proposals in enumerate(((dict(GOOD, permit=True),), (dict(GOOD, paper=["install"]),),
                                       (dict(GOOD, wire=[]), GOOD))):
            with self.subTest(case=i):
                root = self.root/str(i)
                result = self.exercise(*proposals, root=root)
                self.assertEqual(result["status"], "Blocked")
                self.assert_no_publication(root/"runs/job")
        with self.assertRaises(Halt):
            runtime.produce(self.root, SOURCE, "unapproved")

    def test_causal_approvals_and_replay(self):
        stats = self.exercise(dict(GOOD, prep=["close"]), GOOD, mode="causal")
        self.assertEqual(stats["status"], "Delivered")
        self.assertEqual(stats["tools"], 5)
        self.assertEqual(self.row("instance")["attempts"][1]["retained"], [])
        self.assertEqual([v["strategy"] for v in self.row("g2")["versions"]], ["design", "map"])

    def test_late_rejected_nomination_preserves_prior_failures(self):
        result = self.exercise(dict(GOOD, paper=[]), dict(GOOD, wire=["file"]), mode="causal")
        self.assertEqual(result["status"], "Blocked")
        self.assertEqual(result["attempts"], 1)
        self.assertEqual(self.row("g3")["attempts"][0]["results"]["paper"]["defect"], {"missing": ["saved"]})
        self.assert_no_publication(self.job)

    def test_repair_asks_only_for_tradeoffs_and_charges_all_tools(self):
        stats = self.exercise(dict(GOOD, prep=["close"]), {"0_make_ready": "close"},
                              {"0_make_ready": "hold"}, mode="intent")
        self.assertEqual(self.requests[1]["schema"]["required"], ["0_make_ready"])
        self.assertIn("Failed plan", self.requests[2]["text"])
        self.assertEqual(stats["status"], "Delivered")
        self.assertEqual(stats["calls"], 3)
        self.assertEqual(stats["tools"], 10)
        self.assertEqual(self.row("g2")["versions"][-1]["proposed"], GOOD)

    def test_bad_assignment_is_not_silently_replaced(self):
        for index, wrong in enumerate(({}, {"0_make_ready": "file"},
                                       {"0_make_ready": "hold", "extra": "send"})):
            root = self.root/str(index)
            stats = self.exercise(dict(GOOD, prep=[]), wrong, mode="intent", root=root)
            self.assertEqual(stats["status"], "Blocked")
            self.assertEqual(stats["tools"], 2)
            self.assert_no_publication(root/"runs/job")

    def test_replenishment_requires_a_new_authorized_choice_and_reinspection(self):
        from test_playbook_causal import example
        order = example()
        order["initial"].append("held")
        order["handoff"] = ["held"]
        raw = encode(order)
        first = dict(prep=[], sun=["close"], rain=["close"])
        base = self.exercise(first, mode="intent", raw=raw, root=self.root/"old")
        self.assertEqual(base["status"], "Blocked")
        choice = dict(sun="add_regain", rain="add_regain")
        trial = self.exercise(first, choice, mode="conflict", raw=raw)
        self.assertEqual((trial["calls"], trial["attempts"], trial["status"]), (2, 3, "Delivered"))
        before, linked, edited = self.row("g2")["versions"]
        self.assertEqual(edited["strategy"], "edit")
        self.assertEqual(edited["parent"], version(linked))
        self.assertEqual(self.row("policy")["branches"]["sun"], ["open", "regain", "close"])
        self.assertEqual(self.row("evidence")["result"]["checked"], 2)
        self.assertEqual(self.row("instance")["attempts"][-1]["retained"], ["prep"])

    def test_final_inspector_rejects_wrong_product_even_if_presented_for_release(self):
        # Inject a defective candidate directly at the handoff, without changing the inspector.
        plant = Plant(self.root)
        save_new(self.root/"input.json", SOURCE)
        db = Ledger(plant, "job")
        cell = runtime.Cell(Guard(db, runtime.Inputs(self.root)), Local("q40"), "adaptive")
        bad = dict(contract="policy/1", order=version(ORDER), prep=["hold"],
                   branches=dict(paper=["file"], wire=[]))
        g1 = db.put("L3", "g1", dict(order=ORDER))
        g2 = db.put("L3", "g2", dict(g1=g1))
        db.put("L1", "g3", dict(g2=g2, product=version(bad)))
        with self.assertRaises(Halt):
            cell.tool("L1", runtime.QA, ORDER, bad)
        self.assertEqual(cell.guard.calls, 0)
        with self.assertRaisesRegex(Halt, "QA denied"):
            runtime.release(cell, ORDER, bad)
        self.assertEqual(self.row("evidence")["result"]["verdict"], "Fail")
        self.assert_no_publication(self.job)

    def test_stop_during_inference_quarantines_the_unfinished_job(self):
        plant = Plant(self.root)

        def interrupt():
            plant.request_stop()
            return GOOD

        with self.assertRaisesRegex(Halt, "GOV stop"):
            self.exercise(interrupt)
        self.assertFalse(self.job.exists())
        self.assert_no_publication(self.root/".pending/job")
        with self.assertRaises(Halt):
            runtime.verify(self.root, SOURCE, "adaptive")

    def test_fault_is_charged_and_replayed_but_is_not_a_quality_repair(self):
        stats = self.exercise(TimeoutError(), GOOD)
        self.assertEqual((stats["status"], stats["recoveries"], stats["repairs"]), ("Delivered", 1, 0))
        self.assertEqual((stats["input_tokens"], stats["output_tokens"]), (200, 280+20))
        Plant(self.root).stop()
        with self.assertRaises(Halt):
            runtime.verify(self.root, SOURCE, "adaptive")

    def test_insufficient_context_cannot_reach_generation_or_release(self):
        self.count.return_value = 4096
        with patch.object(Local, "generate", side_effect=AssertionError("unfunded call")) as generate:
            try:
                stats = runtime.produce(self.root, SOURCE, "adaptive")
            except Halt:
                self.assertFalse(self.job.exists())
                self.assert_no_publication(self.root/".pending/job")
            else:
                self.assertEqual(stats["status"], "Exhausted")
                self.assertEqual(stats, runtime.verify(self.root, SOURCE, "adaptive"))
                self.assert_no_publication(self.job)
            generate.assert_not_called()

    def test_resealed_material_drift_wrong_order_and_controller_all_fail_replay(self):
        self.exercise(GOOD)
        with self.assertRaises(Halt):
            runtime.verify(self.root, SOURCE, "agent")
        with self.assertRaises(Halt):
            runtime.verify(self.root, SOURCE+b" ", "adaptive")
        seal = self.job/"manifest.json"
        original = read(seal)
        for key in ("policy", "g2", "instance", "evidence", "permit", "events"):
            with self.subTest(file=key):
                path = self.job/(key+(".jsonl" if key == "events" else ".json"))
                raw = read(path)
                if key == "events":
                    damaged = raw.replace(b'"sender": "GOV"', b'"sender": "L1"')
                else:
                    damaged = encode(dict(decode(raw), extra="changed"))
                self.assertNotEqual(damaged, raw)
                path.write_bytes(damaged)
                seal.write_bytes(encode(decode(original) | {path.name: digest(damaged)}))
                audit(self.job)
                with self.assertRaises(Halt):
                    runtime.verify(self.root, SOURCE, "adaptive")
                path.write_bytes(raw)
                seal.write_bytes(original)
