"""Control fixtures only. Responses here are not evidence of model performance."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cpe.folio import control
from cpe.folio.allocation import decide
from cpe.folio.memory import Bank
from cpe.generative.llama import Local
from cpe.plant import Halt, encode, version


class Reader:
    profile = control.PROFILE

    def __init__(self, choices):
        self.choices = choices

    def count(self, message, timeout):
        return 90

    def generate(self, message, limit, seed, timeout):
        return dict(text=encode(self.choices).decode(), prompt=version(Local().prompt(message)),
                    input=90, output=20, seed=seed, limit=False)


def order(count=1):
    sections = [dict(heading=h, question=h+"は？") for h in ("日程", "場所", "参加費", "定員")]
    texts = ["初日は月曜日", "会場は本社", "無料", "定員十人"]
    return dict(title="発表会", request="決定事項を出典付きで報告", sections=sections[:count],
                sources=[dict(origin="決議", text=t, id=f"s{i}") for i, t in enumerate(texts, 1)])


class Publications(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bank = Bank("demo")

    def produce(self, ticket="parent", data=None, choices=None, accepted=True):
        data = data or order()
        choices = choices or {f"q{i}": f"s{i}" for i in range(1, len(data["sections"])+1)}
        path, raw = self.root/ticket, encode(data)
        view = control.prepare(path, raw, Reader(choices), principal="client", ticket=ticket, mode="reader")
        review = decide(view, "independent", [[accepted] for _ in view["offers"]])
        control.finish(path, raw, view["seal"], review, version(review))
        return path, raw, view["seal"], version(review)

    def pins(self, data):
        raw = encode(data)
        (self.root/"input.json").write_bytes(raw)
        return control.inputs(self.root, raw)

    def resolve(self, data, principal="client"):
        return self.bank.resolve(principal, data, self.pins(data))

    def test_qualified_parts_only_and_no_transitive_publication(self):
        parent = self.produce()
        token = self.bank.add(*parent)
        meta = self.bank.summary()[token]
        self.assertEqual(meta["review"], parent[3])
        self.assertNotIn("sources", meta)
        data = order(2)
        data["sources"][0]["text"], data["sources"][2]["text"] = "無料", "初日は月曜日"
        data["sections"].reverse()
        dest, raw = self.root/"child", encode(data)
        view = control.prepare(dest, raw, Reader({"q1": "s2"}), principal="client", ticket="child",
                               mode="reader", inherited=self.bank)
        self.assertEqual(view["offers"], [["s2"], ["s3"]])
        self.assertEqual(set(view["fixed"]), {"q2"})
        self.assertEqual(view["fixed"]["q2"]["parent"], token)
        self.assertEqual(len(view["fixed"]["q2"]["certificate"]), 64)
        pins = control.inputs(dest, raw)
        self.bank.validate(view, pins)
        with self.assertRaises(Halt):
            self.bank.add(dest, raw, view["seal"], parent[3])
        for other in (Bank("other"), Bank("demo", 2)):
            other.add(*parent)
            with self.assertRaises(Halt):
                other.validate(view, pins)
        self.bank.withdraw(token)
        self.assertEqual(self.bank.resolve("client", data, pins), {})
        with self.assertRaises(Halt):
            self.bank.validate(view, pins)
        with self.assertRaises(Halt):
            self.bank.add(*parent)

    def test_scope_and_whole_corpus(self):
        self.bank.add(*self.produce())
        self.assertEqual(self.resolve(order(), "other"), {})
        for key in ("request", "title"):
            self.assertEqual(self.resolve(dict(order(), **{key: "異なる"})), {})
        for key in ("heading", "question"):
            data = order()
            data["sections"][0][key] += "改"
            self.assertEqual(self.resolve(data), {})
        for key in ("origin", "text"):
            data = order()
            data["sources"][-1][key] += "改"
            self.assertEqual(self.resolve(data), {})
        self.assertEqual(self.resolve(dict(order(), sources=order()["sources"][:-1])), {})
        data = dict(order(4), pairs=["春", "秋"])
        self.assertEqual(self.resolve(data), {})
        self.bank.add(*self.produce("pairs", data))
        self.assertEqual(len(self.resolve(data)), 4)
        self.assertEqual(self.resolve(dict(data, pairs=["秋", "春"])), {})
        data["sections"].reverse()
        self.assertEqual(self.resolve(data), {})

    def test_corrupt_and_stale(self):
        parent = self.produce()
        with self.assertRaises(Halt):
            self.bank.add(*parent[:3], "0"*64)
        with self.assertRaises(Halt):
            self.bank.add(*self.produce("rejected", accepted=False))
        token = self.bank.add(*parent)
        with self.assertRaises(Halt):
            self.bank.resolve("client", order(2), self.pins(order()))
        for file in ("STOP", "input.json", "runs/prepare/g3.json", "runs/job/delivery.zip"):
            path = parent[0]/file
            before = path.read_bytes() if path.exists() else None
            path.write_bytes(b"changed")
            with self.assertRaises(Halt):
                self.bank.proof(token)
            with self.assertRaises(Halt):
                self.resolve(order())
            if before is None:
                path.unlink()
            else:
                path.write_bytes(before)
        self.assertEqual(self.resolve(order())["q1"]["parent"], token)

    def test_expiry_and_conflicts(self):
        with patch("cpe.folio.memory.time", return_value=10):
            token = self.bank.add(*self.produce(), expires=20)
            rival = self.bank.add(*self.produce("rival", choices={"q1": "s2"}))
            with self.assertRaises(Halt):
                self.resolve(order())
            self.bank.withdraw(rival)
            data = dict(order(2), sections=order(2)["sections"][1:])
            self.bank.add(*self.produce("duplicate", data))
            with self.assertRaises(Halt):
                self.resolve(order(2))
            self.assertEqual(self.resolve(order())["q1"]["parent"], token)
        with patch("cpe.folio.memory.time", return_value=20):
            self.assertEqual(self.resolve(order()), {})
            with self.assertRaises(Halt):
                self.bank.proof(token)

    def test_fully_inherited_still_needs_live_authority(self):
        token = self.bank.add(*self.produce())
        for name in ("before", "after"):
            dest, raw = self.root/name, encode(order())
            view = control.prepare(dest, raw, Reader({}), principal="client", ticket=name,
                                   mode="contrast", inherited=self.bank)
            with self.assertRaises(Halt):
                decide(view, "independent", [[True]])
            receipt = decide(view, "independent", [])
            self.assertEqual(receipt["decisions"], 0)
            args = dest, raw, view["seal"], receipt, version(receipt)
            with self.assertRaises(Halt):
                control.finish(*args)
            if name == "before":
                result = control.finish(*args, inherited=self.bank)
                self.assertEqual((result["calls"], result["status"]), (0, "Delivered"))
                self.assertEqual(control.verify(*args[:3], args[-1], inherited=self.bank), result)
            else:
                self.bank.withdraw(token)
                with self.assertRaises(Halt):
                    control.finish(*args, inherited=self.bank)
                self.assertFalse((dest/"runs/job").exists())
