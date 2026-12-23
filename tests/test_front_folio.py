"""Client consent, distinct review authority and revocable folio reuse.

Only the inference endpoint is simulated. The journal, worker, Core gates,
replay, production of delivery.zip and its delivery checks are real.
"""
from base64 import b64encode
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from cpe.generative.llama import Local
from cpe.plant import Halt, decode, encode, version
from cpe_front import core, service


def propose(model, message, limit, seed, timeout):
    answer = {k: "none" if k.startswith("alt_") else "s"+k[1:]
              for k in message["schema"]["properties"]}
    return dict(text=encode(answer).decode(), input=100, output=16, seed=seed,
                prompt=version(model.prompt(message)))


def command(item, op, **fields):
    body = dict(v=1, op=op, **fields)
    if item:
        body.update({k: item[k] for k in ("id", "rev", "pin")})
    return body


class FolioFrontTests(TestCase):
    principal = "alice"

    def setUp(self):
        self.enterContext(patch.object(core, "_available", return_value=True))
        self.enterContext(patch.object(Local, "__enter__", lambda model: model))
        self.enterContext(patch.object(Local, "__exit__", lambda *_: None))
        self.enterContext(patch.object(Local, "count", return_value=100))
        self.enterContext(patch.object(Local, "generate", propose))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.open_service()

    def open_service(self):
        self.app = service.Service(self.root)
        self.addCleanup(self.app.close)

    def client(self, item, op, **fields):
        return self.app.action(self.principal, "client", command(item, op, **fields))["case"]

    def owner(self):
        return self.app.state("management", "owner")

    def settled(self, item, status):
        self.app.pool.submit(lambda: None).result(timeout=30)
        item = self.app.state(self.principal, "client", item["id"])["case"]
        self.assertEqual(item["status"], status, item["reason"])
        return item

    def ready(self, child=False):
        order = dict(title="内覧会", request="来場者用に原文を出典付きで引用してください。",
                     sections=[dict(heading="日時", question="開催日はいつですか。")],
                     sources=[dict(id="s1", origin="決定", text="開催日は来月の一日です。"),
                              dict(id="s2", origin="案内", text="会場は公会堂です。")])
        if child:
            order["sections"].append(dict(heading="場所", question="会場はどこですか。"))
        item = self.client(self.client(None, "new"), "upload", filename="folio.json",
                           data=b64encode(encode(order)).decode())
        item = self.client(item, "save", fields=dict(goal=order["title"], request=order["request"]))
        return self.settled(self.client(item, "check"), "Ready")

    def waiting(self, child=False):
        submitted = self.client(self.ready(child), "go", consent=True)
        return self.settled(submitted, "AwaitingQA")

    def rubric(self, item):
        return next(r for r in self.owner()["rubrics"] if r["id"] == item["id"])

    def attest(self, rubric, flags):
        self.app.action("management", "owner", command(rubric, "attest", flags=flags))

    def download(self, item):
        return self.app.download(self.principal, "client", item["id"], 1)[1]

    def review(self, item, share, outcome="accept"):
        return self.client(item, "review", share=share, outcome=outcome, fit=True, useful=True,
                           score=4, note="出典を確認")

    def test_explicit_consent_and_independent_versioned_attestation(self):
        item = self.ready()
        for attempt in ({}, {"consent": False}, {"consent": 1}):
            with self.assertRaises(Halt):
                self.client(item, "go", **attempt)
        self.assertEqual(self.owner()["rubrics"], [])
        waiting = self.settled(self.client(item, "go", consent=True), "AwaitingQA")
        with self.assertRaises(Halt):
            self.download(waiting)
        self.assertFalse(self.app.state("alice", "client").get("rubrics"))
        rubric = self.rubric(waiting)
        body = command(rubric, "attest", flags=[[True]])
        for actor, role in (("alice", "owner"), ("alice", "client"), ("bob", "client")):
            with self.assertRaises(Halt):
                self.app.action(actor, role, body)
        for invalid in (dict(body, pin="0"*64), {k: v for k, v in body.items() if k != "pin"},
                        dict(body, rev=item["rev"]), dict(body, flags=[[1]]),
                        dict(body, flags=[]), dict(body, chosen=["s1"])):
            with self.assertRaises(Halt):
                self.app.action("management", "owner", invalid)
        self.app.close()
        self.open_service()
        self.assertEqual(self.rubric(waiting), rubric)
        self.app.action("management", "owner", body)
        item = self.settled(waiting, "Delivered")
        with self.assertRaises(Halt):
            self.app.action("management", "owner", body)
        with ZipFile(BytesIO(self.download(item))) as package:
            self.assertEqual(decode(package.read("evidence.json"))[0]["id"], "s1")
        decisions = [r for r in self.app.log.history(item["id"]) if r["action"] == "attest"]
        self.assertEqual([(r["actor"], r["role"]) for r in decisions], [("management", "owner")])
        self.assertTrue(decisions[0]["decision"])
        self.review(item, False)
        self.assertFalse(self.rubric(self.waiting())["fixed"])

    def test_cancel_and_stop_revoke_open_reviews(self):
        a, b = self.waiting(), self.waiting()
        reviews = [self.rubric(i) for i in (a, b)]
        self.client(a, "cancel")
        self.settled(a, "Cancelled")
        self.assertEqual(self.owner()["rubrics"], reviews[1:])
        for op in ("stop", "resume"):
            self.app.action("management", "owner", command(self.owner()["site"], op))
        self.settled(b, "Blocked")
        self.assertEqual(self.owner()["rubrics"], [])
        for item, form in zip((a, b), reviews, strict=True):
            with self.assertRaises(Halt):
                self.attest(form, [[True]])
            with self.assertRaises(Halt):
                self.download(item)

    def test_declined_review_does_not_release(self):
        item = self.waiting()
        self.attest(self.rubric(item), [[False]])
        self.settled(item, "Blocked")
        with self.assertRaises(Halt):
            self.download(item)

    def test_valid_form_cannot_replace_a_lost_prepare_seal(self):
        item = self.waiting()
        form = self.rubric(item)
        run = self.app.log.get(item["id"])["runs"][-1]
        path = self.app.work/run["root"]/"runs"
        (path/"prepare/manifest.json").unlink()
        try:
            self.attest(form, [[True]])
        except Halt:
            pass  # Either refuse at the boundary or quarantine in the worker.
        self.app.pool.submit(lambda: None).result(timeout=30)
        self.assertFalse((path/"job/permit.json").exists())
        with self.assertRaises(Halt):
            self.download(item)

    def test_reuse_stays_with_client_and_needs_fresh_release(self):
        item = self.waiting()
        self.attest(self.rubric(item), [[True]])
        self.review(self.settled(item, "Delivered"), True)
        self.principal = "bob"
        unrelated = self.waiting()
        self.assertFalse(self.rubric(unrelated)["fixed"])
        self.client(unrelated, "cancel")
        self.principal = "alice"
        child = self.waiting()
        form = self.rubric(child)
        self.assertTrue(form["fixed"])
        with self.assertRaises(Halt):
            self.download(child)
        self.attest(form, [])
        delivered = self.settled(child, "Delivered")
        self.assertTrue(self.download(delivered))
        with self.assertRaises(Halt):
            self.review(delivered, True)
        self.assertEqual(self.review(delivered, False)["status"], "Accepted")

    def test_publication_is_explicit_and_withdrawal_invalidates_pending_reuse(self):
        item = self.waiting()
        self.attest(self.rubric(item), [[True]])
        parent = self.settled(item, "Delivered")
        with self.assertRaises(Halt):
            self.client(parent, "withdraw")
        with self.assertRaises(Halt):
            self.client(parent, "review", outcome="accept", fit=True, useful=True, score=4, note="")
        with self.assertRaises(Halt):
            self.review(parent, True, "conditional")
        with self.assertRaises(Halt):
            self.review(parent, 1)
        published = self.review(parent, True)
        self.assertEqual(published["status"], "Accepted")
        child = self.waiting(child=True)
        form = self.rubric(child)
        self.assertTrue(form["fixed"])
        with self.assertRaises(Halt):
            self.attest(form, [[True], [True]])
        with self.assertRaises(Halt):
            self.app.action("bob", "client", command(published, "withdraw"))
        self.client(published, "withdraw")
        with self.assertRaises(Halt):
            self.client(published, "withdraw")
        with self.assertRaises(Halt):
            self.attest(form, [[True]])
        with self.assertRaises(Halt):
            self.download(child)
        fresh = self.waiting(child=True)
        self.assertFalse(self.rubric(fresh)["fixed"])

    def test_expiry_and_inherited_veto(self):
        item = self.waiting()
        self.attest(self.rubric(item), [[True]])
        self.review(self.settled(item, "Delivered"), True)
        child = self.waiting()
        form = self.rubric(child)
        with self.assertRaises(Halt):
            self.app.action("alice", "owner", command(form, "veto"))
        self.app.action("management", "owner", command(form, "veto"))
        self.settled(child, "Blocked")
        timed = self.waiting()
        card = self.rubric(timed)
        with patch.object(service, "time", return_value=card["until"]+1):
            self.assertFalse(self.owner()["rubrics"])
        self.settled(timed, "Exhausted")
        with self.assertRaises(Halt):
            self.attest(card, [])

    def test_disputed_delivery_reopens_all_questions(self):
        first = self.waiting()
        self.attest(self.rubric(first), [[True]])
        self.review(self.settled(first, "Delivered"), True)
        child = self.waiting()
        self.attest(self.rubric(child), [])
        child = self.settled(child, "Delivered")
        opened = self.client(child, "review", share=False, outcome="defect", fit=False, useful=False,
                             score=1, note="引用がいまの意図に合いません")
        fresh = self.settled(opened, "AwaitingQA")
        self.assertEqual(self.rubric(fresh)["fixed"], {})
        self.attest(self.rubric(fresh), [[False]])
        self.settled(fresh, "Blocked")
