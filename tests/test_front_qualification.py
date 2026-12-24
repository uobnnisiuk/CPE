from pathlib import Path
import os
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import patch

from bench_qualification import CLIENT, act, check, site
from cpe.plant import Halt, decode, digest, read, encode
from cpe_front import qualification as q, core
from test_dispatch import sample


class QualificationTests(TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))
        self.raw, self.qa = sample()
        self.book = self.base/"catalog"
        self.book.write_bytes(q.build([sample(), sample("clearing")]))
        self.app = self.enterContext(site(self.base/"site", self.book, False))

    def ready(self):
        item = check(self.app, "sample", self.raw)
        self.assertEqual(item["status"], "Ready")
        self.assertNotIn("authority", item["check"])
        self.assertIn("追加12例", str(item["check"]["criteria"]))
        return item

    def completed(self, item):
        self.app.pool.submit(lambda: None).result(timeout=20)
        return self.app.state(*CLIENT, item["id"])["case"]

    def test_optional_activation_cannot_downgrade_agreement(self):
        item = self.ready()
        with patch.dict(os.environ):
            os.environ.pop(q.BOOK)
            os.environ.pop(q.APPROVAL)
            with patch.object(core, "_available", return_value=True):
                with self.assertRaises(Halt):
                    act(self.app, item, "go")
                self.assertEqual(check(self.app, "sample", self.raw, ".verified.json")["status"], "Draft")
        with self.assertRaises(Halt):
            act(self.app, item, "go", authority={})
        self.assertEqual(check(self.app, "unknown", self.raw+b" ", ".verified.json")["status"], "Draft")

    def test_withdrawal_during_queue_blocks_dispatch(self):
        release = Event()
        self.app.pool.submit(release.wait, 20)
        try:
            order = act(self.app, self.ready(), "go")
            self.book.write_bytes(b"{}")
        finally:
            release.set()
        self.assertEqual(self.completed(order)["status"], "Blocked")
        self.assertFalse(any(self.app.work.rglob("permit.json")))

    def test_accepted_release_cannot_be_retrieved_or_reviewed_after_revocation(self):
        order = self.completed(act(self.app, self.ready(), "go"))
        self.assertEqual(order["status"], "Delivered")
        self.assertEqual(self.app.download(*CLIENT, order["id"], 1)[0], "delivery.zip")
        with patch.dict(os.environ, {q.APPROVAL: "0"*64}):
            with self.assertRaises(Halt):
                self.app.download(*CLIENT, order["id"], 1)
            with self.assertRaises(Halt):
                act(self.app, order, "review", outcome="accept", score=5, note="", fit=True, useful=True)
        with patch.object(core, "delivery", wraps=core.delivery) as wrapped:
            def withdraw(*args):
                blob = wrapped._mock_wraps(*args)
                self.book.write_bytes(b"{}")
                return blob
            wrapped.side_effect = withdraw
            with self.assertRaises(Halt):
                self.app.download(*CLIENT, order["id"], 1)

    def test_invalid_revision_and_overlap_before_go(self):
        fake = self.base/"wrong"
        fake.write_bytes(b"wrong")
        with patch.dict(os.environ, {"E9_Q40": str(fake), "E4_SERVER": str(fake)}):
            self.assertEqual(check(self.app, "partial", sample("clearing")[0])["status"], "Draft")
            self.ready()
        row = decode(self.qa)
        row["policy"][0] = decode(self.raw)["interface"]["tests"][0]
        with self.assertRaises(Halt):
            q.build([(self.raw, encode(row))])
        with self.assertRaises(Halt):
            q.build([sample(), sample()])

    def test_bad_bound_check_rejects_even_full_coverage(self):
        row = decode(self.qa)
        answer = row["policy"][-1]["expected"]
        answer[next(iter(answer))] += 1
        blob = q.build([(self.raw, encode(row))])
        self.book.write_bytes(blob)
        os.environ[q.APPROVAL] = digest(blob)
        item = self.completed(act(self.app, self.ready(), "go"))
        self.assertEqual(item["status"], "Blocked")
        self.assertFalse(any(self.app.work.rglob("delivery.zip")))
        evidence, = self.app.work.rglob("evidence.json")
        self.assertNotEqual(decode(read(evidence))["result"]["verdict"], "Pass")
