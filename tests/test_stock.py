import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from cpe import stock
from cpe.plant import Halt, Plant, decode, encode, read, version

FIRST = Path("records/e24/acquisition/edition.json")


class Editions(unittest.TestCase):
    def setUp(self):
        area = TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.plant = Plant(self.root)
        self.first = stock.validate(decode(read(FIRST)))
        self.k, self.other = sorted(self.first["entries"])[:2]
        self.approved = version(self.first)

    def test_atomic_install_preserves_history_and_rejects_rollback(self):
        with self.assertRaises(Halt):
            stock.install(self.plant, FIRST, "a"*64)
        stock.install(self.plant, FIRST, self.approved)
        revoked = stock.edition(self.first, {}, version("reason"), [self.k])
        path = self.root/"revoked"
        path.write_bytes(encode(revoked))
        stock.install(self.plant, path, version(revoked))
        with self.assertRaises(Halt):
            stock.install(self.plant, FIRST, self.approved)
        self.assertEqual(read(self.root/"stock.json"), read(path))
        self.assertEqual(read(self.root/"editions"/self.approved), read(FIRST))

    def test_partial_restore_cannot_undo_a_withdrawal(self):
        stock.install(self.plant, FIRST, self.approved)
        revoked = stock.edition(self.first, {}, version("reason"), [self.k])
        path = self.root/"revoked"
        path.write_bytes(encode(revoked))
        stock.install(self.plant, path, version(revoked))
        active = self.root/"stock.json"
        active.unlink()
        with self.assertRaises(Halt):
            stock.install(self.plant, FIRST, self.approved)
        active.write_bytes(read(FIRST))
        with self.assertRaises(Halt):
            stock.current(self.plant, self.approved)
        active.write_bytes(read(path))
        (self.root/"editions"/self.approved).write_bytes(b"damaged")
        with self.assertRaises(Halt):
            stock.current(self.plant, version(revoked))

    def test_descendants_and_reintroduction(self):
        term = "sum(prefix(series))"
        key = stock.identity(term)
        entry = dict(term=term, origin="f"*64, evidence="a"*64, epoch=2, parents=[self.k])
        grown = stock.edition(self.first, {key: entry}, version("test"))
        dead = stock.edition(grown, {}, version("withdraw"), [self.k])
        self.assertEqual(set(dead["withdrawn"]), {key, self.k})
        with self.assertRaises(Halt):
            stock.edition(dead, {key: entry}, version("reintroduce"))
        dead["withdrawn"].pop(key)
        with self.assertRaises(Halt):
            stock.validate(dead)

    def test_version_and_substitution(self):
        for field, value in (("abi", "a"*64), ("scope", "expanded"), ("parent", version("new"))):
            with self.assertRaises(Halt):
                stock.validate(dict(self.first, **{field: value}))
        self.first["entries"][self.k]["term"] = self.first["entries"][self.other]["term"]
        with self.assertRaises(Halt):
            stock.validate(self.first)
        self.plant.stop()
        with self.assertRaises(Halt):
            stock.install(self.plant, FIRST, self.approved)
