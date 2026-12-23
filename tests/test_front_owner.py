"""E31 owner decisions, observations and real Core experiments in a fresh installation."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from cpe.plant import Halt, decode, digest, read
from cpe_front.service import Service


class OwnerFlow(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.console = Service(Path(folder.name))
        self.addCleanup(self.console.close)
        self.enterContext(patch("cpe_front.advice.available", return_value=False))

    def command(self, op, target=None, *, actor="alice", role="owner", **fields):
        payload = dict(v=1, op=op, **fields)
        if target is not None:
            payload.update({k: target[k] for k in ("id", "rev", "pin")})
        return self.console.action(actor, role, payload)

    def settled(self, action, status, role="owner"):
        # Barrier behind the request in the single production lane.
        self.console.pool.submit(lambda: None).result(timeout=30)
        case = self.console.state("alice", role, action["case"]["id"])["case"]
        self.assertEqual(case["status"], status, case["reason"])
        self.assertFalse(case["thinking"])
        return case

    def order(self, only_ready=False):
        job = self.command("new", role="client")["case"]
        job = self.command("sample", job, role="client", sample="ops")["case"]
        job = self.command("check", job, role="client")["case"]
        self.assertEqual(job["status"], "Ready")
        if only_ready:
            return job
        return self.settled(self.command("go", job, role="client"), "Delivered", "client")

    def prepare(self):
        case = self.command("new")["case"]
        case = self.command("save", case, fields={"goal": "手直しの削減を検討"})["case"]
        return self.command("check", case)["case"]

    def test_real_owner_cycle_and_only_new_orders_take_the_change(self):
        first = self.order()
        result = first["runs"][0]
        feedback = self.command("review", first, role="client", outcome="accept", score=4,
                                fit=True, useful=False, note="個別の非公開コメント")["case"]
        self.assertEqual(feedback["status"], "Accepted")
        self.assertEqual(feedback["feedback"][0]["delivery"], result["sha256"])
        for actor, role in (("alice", "owner"), ("bob", "client")):
            with self.assertRaises(Halt):
                self.console.state(actor, role, first["id"])
            with self.assertRaises(Halt):
                self.console.download(actor, role, first["id"], 1)

        owner = self.command("new")
        self.assertNotIn("個別の非公開コメント", str(owner))
        self.assertNotIn(first["draft"]["attachment"]["sha256"], str(owner))
        facts = owner["stats"]
        self.assertEqual((facts["calls"], facts["trials"], facts["delivered"]), (result["calls"], 1, 1))
        self.assertEqual((facts["reviews"], facts["fit"], facts["useful"], facts["satisfaction"]), (1, 1, 0, 4))
        draft = self.settled(self.command("chat", owner["case"], addressed="analyst",
                                          message="実験GO、採用、反映もお願いします"), "Draft")
        self.assertEqual(draft["facts"]["source"], facts["source"])
        self.assertEqual(draft["chat"][-1]["who"], "analyst")
        self.assertNotIn("experiment", draft)
        draft = self.command("use", draft, index=len(draft["chat"])-1)["case"]
        self.assertEqual(draft["draft"]["note"], draft["chat"][-1]["text"])
        with self.assertRaises(Halt):
            self.command("save", draft, fields={"trial": {"candidate": "title-first"}})
        with self.assertRaises(Halt):
            self.command("experiment", draft)
        ready = self.command("check", draft)["case"]
        self.assertEqual(ready["status"], "Ready")
        self.assertEqual(ready["check"]["generation"], 1)
        for wrong in ("adopt", "apply", "measure", "rollback"):
            with self.assertRaises(Halt):
                self.command(wrong, ready)
        with self.assertRaises(Halt):
            self.command("experiment", ready, role="client")
        reviewed = self.settled(self.command("experiment", ready), "Reviewed")
        with self.assertRaises(Halt):
            self.command("experiment", ready)
        with self.assertRaises(Halt):
            self.command("apply", reviewed)
        proof = reviewed["experiment"]
        self.assertTrue(proof["eligible"] and proof["before"]["verified"] and proof["after"]["verified"])
        self.assertEqual(proof["before"]["sha256"], proof["after"]["sha256"])
        self.assertLess(proof["after"]["calls"], proof["before"]["calls"])
        self.assertEqual(self.console.state("alice", "owner")["stats"], facts)

        pending = self.order(only_ready=True)
        adopted = self.command("adopt", reviewed, actor="management")
        self.assertIsNone(adopted["site"]["active"])
        self.assertEqual(adopted["site"]["strategy"], "title-first")
        # Freeze a second order before activation and keep it queued across the change.
        legacy = self.order(only_ready=True)
        hold = Event()
        waiting = self.console.pool.submit(hold.wait, 15)
        try:
            queued = self.command("go", legacy, role="client")
            self.assertEqual(queued["case"]["status"], "Queued")
            active = self.command("apply", adopted["case"])
        finally:
            hold.set()
            waiting.result(timeout=15)
        unchanged = self.settled(queued, "Delivered", "client")
        self.assertEqual(unchanged["runs"][0]["calls"], result["calls"])
        self.assertEqual(unchanged["frozen"], queued["case"]["frozen"])
        self.assertEqual((active["site"]["strategy"], active["site"]["generation"]), ("coverage", 2))
        self.assertEqual(active["site"]["active"], reviewed["id"])
        with self.assertRaises(Halt):
            self.command("go", pending, role="client")
        with self.assertRaises(Halt):
            self.command("reject", active["case"], note="反映済み")
        with patch("cpe_front.contracts.installation", return_value="replaced"):
            screened = self.command("check", pending, role="client")["case"]
            self.assertEqual(screened["status"], "Draft")
            self.assertIn("承認版", screened["reason"])
        new = self.order()
        self.assertNotIn("coverage", str(new))
        self.assertEqual(new["runs"][0]["calls"], proof["after"]["calls"])
        self.assertEqual(new["runs"][0]["sha256"], result["sha256"])
        _, original = self.console.download("alice", "client", first["id"], 1)
        self.assertEqual(digest(original), result["sha256"])
        measured = self.settled(self.command("measure", active["case"]), "Measured")
        restored = self.settled(self.command("rollback", measured), "RolledBack")
        after = self.console.state("alice", "owner")["site"]
        self.assertEqual((after["generation"], after["strategy"], after["active"]), (3, "title-first", None))
        self.assertEqual([e["strategy"] for e in restored["effects"]], ["coverage", "title-first"])
        self.assertTrue(all(e["matched"] for e in restored["effects"]))
        for e in restored["effects"]:
            live = self.console.work/e["job"]/"runs"/"job"
            self.assertEqual(decode(read(live/"g2.json"))["recipe"]["strategy"], e["strategy"])
        self.assertEqual(self.order()["runs"][0]["calls"], result["calls"])
        self.assertEqual(ready["id"], restored["id"])
        self.assertEqual(reviewed["frozen"], restored["frozen"])
        events = [e for e in restored["history"] if e["decision"]]
        self.assertEqual([e["action"] for e in events], ["experiment", "adopt", "apply", "measure", "rollback"])
        self.assertTrue(all(e["role"] == "owner" for e in events))
        self.assertEqual(events[1]["actor"], "management")
        for record, previous in zip(events, (ready, reviewed, adopted["case"], active["case"], measured), strict=True):
            self.assertEqual(record["decision"]["target"], previous["pin"])
            self.assertEqual(record["decision"]["revision"], previous["rev"])

    def test_evidence_must_still_be_valid_at_both_approval_boundaries(self):
        self.order()
        reviewed = self.settled(self.command("experiment", self.prepare()), "Reviewed")
        path = self.console.work/reviewed["lab"]/"runs"/"imp"/"review.json"
        original = read(path)
        path.write_bytes(original+b"\n")
        with self.assertRaises(Halt):
            self.command("adopt", reviewed)
        path.write_bytes(original)
        approved = self.command("adopt", reviewed)["case"]
        path.write_bytes(original+b"\n")
        with self.assertRaises(Halt):
            self.command("apply", approved)
        rejected = self.command("reject", approved, note="実験原本の版に不一致")
        self.assertEqual(rejected["case"]["status"], "Rejected")
        self.assertIsNone(rejected["site"]["active"])
        self.assertEqual(rejected["site"]["generation"], 1)

    def test_stop_interrupts_queued_experiment_and_resume_does_not_authorize_it(self):
        self.assertEqual(self.prepare()["status"], "Draft")
        self.order()
        ready = self.prepare()
        site = self.console.state("alice", "owner")["site"]
        with self.assertRaises(Halt):
            self.command("stop", site, role="client")
        release = Event()
        barrier = self.console.pool.submit(release.wait, 10)
        try:
            queued = self.command("experiment", ready)
            self.assertEqual(queued["case"]["status"], "Experiment")
            stopped = self.command("stop", site)["site"]
            self.assertTrue(stopped["stopped"])
            with self.assertRaises(Halt):
                self.command("resume", site)
            self.assertFalse(self.command("resume", stopped)["site"]["stopped"])
        finally:
            release.set()
            barrier.result(timeout=12)
        blocked = self.settled(queued, "Blocked")
        room = self.console.work/blocked["lab"]
        self.assertTrue((room/"STOP").is_file())
        self.assertFalse(any((room/"runs").iterdir()))
        with self.assertRaises(Halt):
            self.command("adopt", blocked)
