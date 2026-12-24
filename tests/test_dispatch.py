"""Use a released pre-E38 order. No model, network or withheld labels."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cpe.generative import dispatch as d
from cpe.plant import HERE, Halt, Plant, decode, digest, encode, read, version


def sample(key="backlog"):
    base = HERE.parent/"examples/e26"
    raw = read(base/(key+".json"))
    qa = encode(dict(contract="examples/1", attachment=digest(raw),
                     policy=decode(read(base/"checks"/(key+".json")))))
    return raw, qa


class Portfolio(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.room = Path(tmp.name)
        self.raw, self.qa = sample()
        self.pin = digest(self.qa)

    def produce(self):
        with patch.object(d.Local, "__enter__", side_effect=AssertionError):
            result = d.produce(self.room, self.raw, self.qa, self.pin, "adaptive")
        self.assertEqual((result["route"], result["status"], result["starts"]),
                         ("compose", "Delivered", 0))

    def verify(self):
        return d.verify(self.room, self.raw, self.pin, "adaptive")

    def test_replay_and_noninheritance(self):
        self.produce()
        self.assertEqual(self.verify()["status"], "Verified")
        job = self.room/"runs/job"
        pins = decode(read(job/"g1.json"))["inputs"]
        self.assertEqual(pins["routing"], digest(read(self.room/"route.json")))
        self.assertEqual(pins["assurance"], self.pin)
        self.assertEqual(pins["stock"], d.HEAD)
        with self.assertRaises(Halt):
            d.verify(self.room, self.raw, self.pin, "fixed")
        for rel in ("assurance.json", "route.json", "stock.json", "editions/"+d.EDITS[0][1],
                    "runs/job/gate.json", "runs/job/delivery.zip"):
            path = self.room/rel
            blob = read(path)
            path.write_bytes(blob+b" ")
            with self.assertRaises(Halt, msg=rel):
                self.verify()
            path.write_bytes(blob)
        Plant(self.room).stop()
        with self.assertRaises(Halt):
            self.verify()

    def test_denial_does_not_retry_or_change_route(self):
        bad = decode(self.qa)
        row = bad["policy"][0]["expected"]
        row[next(iter(row))] += 1
        self.pin = version(bad)
        plan = d.decide(self.raw, self.pin, "adaptive")
        self.assertEqual(plan["evidence"], d.decide(self.raw, digest(self.qa), "adaptive")["evidence"])
        result = d.produce(self.room, self.raw, encode(bad), self.pin, "adaptive")
        self.assertEqual((result["starts"], result["status"]), (0, "Blocked"))
        self.assertEqual(self.verify()["status"], "Blocked")
        self.assertFalse((self.room/"runs/job/permit.json").exists())

    def test_no_unapproved_configuration(self):
        for approval, policy in (("0"*64, "adaptive"), (self.pin, "disabled")):
            with self.assertRaises(Halt):
                d.produce(self.room/policy, self.raw, self.qa, approval, policy)
        raw, checks = sample("clearing")
        plan = d.decide(raw, digest(checks), "adaptive")
        self.assertTrue(plan["evidence"]["residual"])
        self.assertTrue(plan["evidence"]["unique"])
        self.assertEqual(d.decide(raw, digest(checks), "fixed")["route"], "whole")
