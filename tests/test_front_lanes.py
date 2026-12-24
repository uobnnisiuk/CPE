"""E40 service scheduling. Only the advisory delay is injected, never the deliveries."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import patch

from cpe.plant import Halt, digest
from cpe_front import advice, core, service


def command(item, op, **fields):
    body = dict(v=1, op=op, **fields)
    if item:
        body.update({k: item[k] for k in ("id", "rev", "pin")})
    return body


class Lanes(TestCase):
    def start(self, lanes=True):
        self.app = service.Service(Path(self.enterContext(TemporaryDirectory())), lanes=lanes)
        self.addCleanup(self.app.close)

    def act(self, item, op, **fields):
        return self.app.action("alice", "client", command(item, op, **fields))["case"]

    def state(self, item):
        return self.app.state("alice", "client", item["id"])["case"]

    def ready(self, sample):
        item = self.act(self.act(None, "new"), "sample", sample=sample)
        item = self.act(item, "check")
        self.assertEqual(item["status"], "Ready", item["reason"])
        return item

    def delivery(self, item, lane):
        delivered = self.state(item)
        self.assertEqual(delivered["status"], "Delivered", delivered["reason"])
        with self.app.log.transaction():
            run = self.app.log.get(item["id"])["runs"][-1]
        self.assertEqual(run["lane"], lane)
        _, data = self.app.download("alice", "client", item["id"], 1)
        self.assertEqual(digest(data), delivered["runs"][-1]["sha256"])
        return data

    @contextmanager
    def stalled_advice(self):
        started, release = Event(), Event()

        def pause(room, speaker, data):
            started.set()
            release.wait(20)
            return advice.guide(speaker, data)

        with patch.object(advice, "advise", side_effect=pause) as worker:
            try:
                job = self.act(self.act(None, "new"), "chat", message="案を検討", addressed="expand")
                self.assertTrue(started.wait(5))
                yield job, worker
            finally:
                release.set()
                self.app.pool.submit(lambda: None).result(timeout=30)

    def test_fifo_control_and_isolated_sheet_lane_deliver_the_same_product(self):
        results = []
        for lanes in (False, True):
            self.start(lanes)
            with self.stalled_advice():
                order = self.act(self.ready("metrics"), "go")
                if lanes:
                    self.app.pool.sheets.submit(lambda: None).result(timeout=15)
                    self.assertEqual(self.state(order)["status"], "Delivered")
                else:
                    self.assertEqual(self.state(order)["status"], "Queued")
            results.append(self.delivery(order, "sheets" if lanes else "main"))
            self.app.close()
        self.assertEqual(results[0], results[1])

    def test_single_model_slot_even_for_chat_on_a_delivered_sheet(self):
        self.start()
        self.enterContext(patch.object(core, "_available", return_value=True))
        start = self.enterContext(patch.object(core.Local, "__enter__", side_effect=AssertionError("unexpected model")))
        with self.stalled_advice() as (_, worker):
            # These two orders must stay behind advice and be cancelled before any model startup.
            code = self.act(self.ready("software"), "go")
            paper = self.act(self.ready("dossier"), "go", consent=True)
            tickets = self.act(self.ready("ops"), "go")
            order = self.ready("expense")
            with self.assertRaises(Halt):
                self.act(order, "go", lane="sheets")
            self.act(order, "go")
            self.app.pool.sheets.submit(lambda: None).result(timeout=15)
            self.delivery(order, "sheets")
            self.act(self.state(order), "chat", message="見直し", addressed="narrow")
            self.app.pool.sheets.submit(lambda: None).result(timeout=15)
            self.assertTrue(self.state(order)["thinking"])
            self.assertEqual(worker.call_count, 1)
            for job in (code, paper, tickets):
                self.assertEqual(self.state(job)["status"], "Queued")
            for job in (code, paper):
                self.assertEqual(self.act(job, "cancel")["status"], "Cancelled")
        start.assert_not_called()
        self.delivery(tickets, "main")
        self.assertEqual(worker.call_count, 2)
        self.assertFalse(self.state(order)["thinking"])

    def test_stop_interlocks_both_lanes_and_discards_late_success(self):
        self.start()
        completed, release = Event(), Event()
        produce = core.produce

        def pause(*args):
            result = produce(*args)
            completed.set()
            release.wait(20)
            return result

        with self.stalled_advice() as (chat, _), patch.object(core, "produce", side_effect=pause) as work:
            try:
                running = self.act(self.ready("selection"), "go")
                self.assertTrue(completed.wait(15))
                queued = self.act(self.ready("expense"), "go")
                self.assertEqual(self.state(queued)["status"], "Queued")
                for op in ("stop", "resume"):
                    site = self.app.state("management", "owner")["site"]
                    self.app.action("management", "owner", command(site, op))
            finally:
                release.set()
        self.assertEqual(work.call_count, 1)
        self.assertEqual(self.state(chat)["chat"][-1]["who"], "system")
        for job in (running, queued):
            self.assertEqual(self.state(job)["status"], "Blocked")
            with self.assertRaises(Halt):
                self.app.download("alice", "client", job["id"], 1)

    def test_stop_signals_both_occupied_plants_before_either_worker_drains(self):
        from concurrent.futures import ThreadPoolExecutor
        from cpe.plant import Plant
        self.start()
        release, signalled = Event(), Event()
        busy = {kind: Event() for kind in ("tickets", "metrics")}
        rooms = {}
        real = Plant.request_stop

        def enter(room, request, name, data, strategy):
            kind = core.check(request, name, data)["kind"]
            rooms[kind] = room
            with Plant(room).lock("worker"):
                busy[kind].set()
                release.wait(15)
            raise Halt("test interruption")

        def latch(plant):
            real(plant)
            if all(Plant(root).stop_file.is_file() for root in rooms.values()):
                signalled.set()

        with patch.object(core, "produce", side_effect=enter), patch.object(Plant, "request_stop", latch):
            with ThreadPoolExecutor(max_workers=1) as operator:
                try:
                    jobs = [self.act(self.ready(k), "go") for k in ("ops", "metrics")]
                    self.assertTrue(all(e.wait(5) for e in busy.values()))
                    site = self.app.state("management", "owner")["site"]
                    stop = operator.submit(self.app.action, "management", "owner", command(site, "stop"))
                    self.assertTrue(signalled.wait(5))
                    self.assertFalse(stop.done())
                finally:
                    release.set()
                self.assertTrue(stop.result(timeout=5)["site"]["stopped"])
            self.app.pool.submit(lambda: None).result(timeout=10)
        for job in jobs:
            self.assertEqual(self.state(job)["status"], "Blocked")

    def test_fully_covered_contract_rechecks_authority_and_requires_no_model_reservation(self):
        import os
        from cpe_front import qualification
        from cpe.generative.dispatch import OnDemand
        from test_dispatch import sample
        from bench_qualification import check
        raw, qa = sample()
        book = Path(self.enterContext(TemporaryDirectory()))/"book"
        blob = qualification.build([(raw, qa)])
        book.write_bytes(blob)
        with patch.dict(os.environ, {qualification.BOOK: str(book),
                                    qualification.APPROVAL: digest(blob), "E4_SERVER": ""}):
            self.start()
            with self.stalled_advice():
                item = check(self.app, "backlog", raw)
                self.assertEqual(item["status"], "Ready")
                from bench_qualification import act, CLIENT
                order = act(self.app, item, "go")
                self.app.pool.sheets.submit(lambda: None).result(timeout=10)
                with self.app.log.transaction():
                    active = self.app.log.get(order["id"])
                    self.assertEqual(active["runs"][0]["lane"], "sheets")
                self.assertEqual(self.app.state(*CLIENT, order["id"])["case"]["status"], "Delivered")
                with self.assertRaises(Halt):
                    OnDemand(None, False).count("not authorized", 1)
