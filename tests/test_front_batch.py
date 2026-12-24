"""A shared management decision must still produce separately gated releases."""
from base64 import b64encode
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from cpe.generative.llama import Local
from cpe.plant import Halt, decode, digest, encode, version
from cpe_front import core, effort, service
from test_front_folio import command, propose


class BatchTests(TestCase):
    def setUp(self):
        # Substitute only the inference endpoint. Use the actual worker,
        # approval journal, sealed graphs, independent QA and delivery replay.
        self.enterContext(patch.object(core, "_available", return_value=True))
        self.enterContext(patch.object(Local, "__enter__", lambda model: model))
        self.enterContext(patch.object(Local, "__exit__", lambda *_: None))
        self.enterContext(patch.object(Local, "count", return_value=100))
        self.enterContext(patch.object(Local, "generate", propose))
        self.app = service.Service(Path(self.enterContext(TemporaryDirectory())))
        self.addCleanup(self.app.close)

    def client(self, item, op, actor="alice", **fields):
        return self.app.action(actor, "client", command(item, op, **fields))["case"]

    def owner(self):
        return self.app.state("management", "owner")

    def settled(self, item, status, actor="alice"):
        self.app.pool.submit(lambda: None).result(timeout=30)
        item = self.app.state(actor, "client", item["id"])["case"]
        self.assertEqual(item["status"], status, item["reason"])
        return item

    def waiting(self, sections, actor="alice"):
        order = dict(title="見学案内", request="出典付きで決定内容を引用してください。",
                     sections=[dict(heading="日時", question="開始時刻は？"),
                               dict(heading="場所", question="会場は？")][:sections],
                     sources=[dict(id="s1", origin="案内", text="十時に開始します。"),
                              dict(id="s2", origin="決定", text="会場は本館です。")])
        item = self.client(None, "new", actor)
        item = self.client(item, "upload", actor, filename="case.json", data=b64encode(encode(order)).decode())
        item = self.client(item, "save", actor, fields=dict(request=order["request"], goal="資料"))
        item = self.client(item, "check", actor)
        self.assertEqual(item["status"], "Ready", item["reason"])
        return self.settled(self.client(item, "go", actor, consent=True), "AwaitingQA", actor)

    def pair(self):
        a, b = self.waiting(1), self.waiting(2)
        batch, = self.owner()["batches"]
        self.assertEqual(batch["pin"], version({k: v for k, v in batch.items() if k != "pin"}))
        self.assertEqual({m["id"] for m in batch["members"]}, {a["id"], b["id"]})
        self.assertEqual([len(q["uses"]) for q in batch["checks"]], [2, 1])
        return a, b, dict(v=1, op="batch", pin=batch["pin"], members=batch["members"], flags=[True, True])

    def submit(self, body):
        self.app.action("management", "owner", body)

    def metrics(self):
        report = self.owner()["effort"]
        with self.app.log.transaction():
            self.assertEqual(report, effort.measure(self.app.log.items()))
        return report

    def test_one_human_session_separate_quality_gates_and_client_acceptance(self):
        a, b, body = self.pair()
        self.submit(body)
        with self.assertRaises(Halt):
            self.submit(body)
        a = self.settled(a, "Delivered")
        b = self.settled(b, "Delivered")
        self.assertFalse(self.owner()["batches"])
        self.assertNotEqual(a["frozen"], b["frozen"])
        reviews = []
        for size, item in enumerate((a, b), 1):
            run, = self.app.log.get(item["id"])["runs"]
            self.assertEqual(run["votes"], [[True]]*size)
            self.assertEqual(run["batch"]["pin"], body["pin"])
            reviews.append(run["approval"])
            _, blob = self.app.download("alice", "client", item["id"], 1)
            job = self.app.work/run["root"]/"runs/job"
            self.assertEqual(decode((job/"permit.json").read_bytes())["package"], digest(blob))
            self.assertEqual(digest((job/"review.json").read_bytes()), run["approval"])
            with ZipFile(BytesIO(blob)) as package:
                self.assertEqual(len(decode(package.read("evidence.json"))), size)
            reviewed = self.client(item, "review", outcome="accept", score=4, note="",
                                   fit=True, useful=True, share=False)
            self.assertEqual(reviewed["status"], "Accepted")
        self.assertNotEqual(*reviews)
        report = self.metrics()
        self.assertEqual([report[k] for k in ("panels", "offers", "votes", "sessions")], [2, 3, 3, 2])
        self.assertEqual([report[k] for k in ("human_votes", "human_sessions", "group_count")], [2, 1, 1])
        self.assertEqual((report["delivered"], report["accepted"], report["calls"]), (2, 2, 2))
        self.assertEqual(report["source_chars"], 2*report["human_source_chars"])
        self.assertLess(report["human_candidate_chars"], report["candidate_chars"])
        self.assertEqual((report["timed_sessions"], report["human_timed_sessions"]), (2, 1))

    def test_one_negative_decision_only_blocks_the_dependent_order(self):
        a, b, body = self.pair()
        self.submit(dict(body, flags=[True, False]))
        self.settled(a, "Delivered")
        self.settled(b, "Blocked")
        with self.assertRaises(Halt):
            self.app.download("alice", "client", b["id"], 1)
        report = self.metrics()
        self.assertEqual((report["rejected"], report["human_negative"], report["negative_votes"]), (1, 1, 1))

    def test_no_cross_client_or_self_review(self):
        self.waiting(1)
        self.waiting(2, "bob")
        self.assertEqual(self.owner()["batches"], [])
        for actor, role in (("alice", "owner"), ("alice", "client"), ("bob", "client")):
            state = self.app.state(actor, role)
            self.assertFalse(state.get("batches"))
            if role == "client":
                self.assertNotIn("effort", state)

    def test_reject_forged_or_stale_approvals_without_changing_either_member(self):
        a, b, body = self.pair()
        for actor, role in (("alice", "owner"), ("alice", "client"), ("bob", "client")):
            with self.assertRaises(Halt):
                self.app.action(actor, role, body)
        first, second = body["members"]
        for invalid in (dict(body, flags=[True]), dict(body, flags=[True, 1]),
                        dict(body, pin="0"*64), dict(body, chosen=["s1"]),
                        dict(body, members=[first, first]), dict(body, members=[first]),
                        dict(body, members=[first, dict(second, rev=second["rev"]-1)]),
                        dict(body, members=[first, dict(second, pin="0"*64)])):
            with self.assertRaises(Halt):
                self.submit(invalid)
        for item in a, b:
            self.assertEqual(self.settled(item, "AwaitingQA"), item)
        self.client(b, "cancel")
        with self.assertRaises(Halt):
            self.submit(body)
        self.assertEqual(self.settled(a, "AwaitingQA"), a)
        rubric, = self.owner()["rubrics"]
        self.submit(command(rubric, "attest", flags=[[True]]))
        self.settled(a, "Delivered")
        self.assertEqual(self.metrics()["group_count"], 0)

    def test_atomic_rollback_before_second_journal_write(self):
        a, b, body = self.pair()
        append = self.app.log.append
        before = deepcopy(self.owner()["batches"])
        writes = []

        def interrupt(item, *args, **kwargs):
            writes.append(item["id"])
            if len(writes) == 2:
                raise Halt("injected journal interruption")
            append(item, *args, **kwargs)

        with patch.object(self.app.log, "append", interrupt), self.assertRaises(Halt):
            self.submit(body)
        self.assertEqual(set(writes), {a["id"], b["id"]})
        for item in a, b:
            self.assertEqual(self.settled(item, "AwaitingQA"), item)
        self.assertEqual(self.owner()["batches"], before)
        self.assertEqual(self.metrics()["sessions"], 0)

    def test_expired_batch_and_global_stop_cannot_be_replayed(self):
        a, b, body = self.pair()
        until = max(m["until"] for m in body["members"])
        with patch.object(service, "time", return_value=until+1):
            with self.assertRaises(Halt):
                self.submit(body)
            self.assertEqual(self.owner()["batches"], [])
        for item in a, b:
            self.settled(item, "Exhausted")
        a, b, body = self.pair()
        self.submit(command(self.owner()["site"], "stop"))
        with self.assertRaises(Halt):
            self.submit(body)
        self.submit(command(self.owner()["site"], "resume"))
        with self.assertRaises(Halt):
            self.submit(body)
        for item in a, b:
            self.settled(item, "Blocked")
        report = self.metrics()
        self.assertEqual((report["expired"], report["stopped"], report["votes"], report["calls"]),
                         (2, 2, 0, 4))
