"""Synthetic observations and installed stock only. No inference or evaluation orders."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cpe import stock
from cpe.generative import runtime, transfer
from cpe.plant import Halt, Plant, encode, version


TOTAL, SIZE = "sum(series)", "count(series)"
CHILD = "minus(sum(series),count(series))"


def entry(term, epoch=1, parents=()):
    return dict(term=term, epoch=epoch, parents=sorted(map(stock.identity, parents)),
                origin=version(["origin", term]), evidence=version(["test", term]))


def initial(*terms):
    return stock.edition(None, {stock.identity(t): entry(t) for t in terms}, version("install"))


def contract():
    cases = []
    for xs in ([], [-2], [5, 5], [0, 7, -2], [-4, 3, 2, 0]):
        n, s = len(xs), sum(xs)
        cases.append(dict(args=[xs], expected=dict(total=s, adjusted=s-n, inverse=n-s, loaded=s+n)))
    return dict(name="summary", args=["events"], tests=cases, spec="Signed events.",
                fields=dict(total="Total.", adjusted="Total less size.",
                            inverse="Size less total.", loaded="Total plus size."))


class Composition(unittest.TestCase):
    def setUp(self):
        self.api = contract()
        self.ids = [stock.identity(t) for t in (TOTAL, SIZE)]
        self.stock = initial(TOTAL, SIZE)

    def test_canonical_sum_and_both_subtractions(self):
        for book in (self.stock, initial(SIZE, TOTAL)):
            self.assertEqual(set(transfer.DEVICE.run(self.api, book)["selected"]), {"total"})
            result = transfer.COMPOSER.run(self.api, book)
            self.assertEqual(result["fits"], dict.fromkeys(self.api["fields"], 1))
            self.assertEqual(result["pairs"], 9)
            parts = [book["entries"][k]["term"].replace("series", "events") for k in sorted(self.ids)]
            self.assertEqual(result["selected"]["loaded"],
                             dict(op="plus", ids=sorted(self.ids), term=f"plus({parts[0]},{parts[1]})"))
            self.assertEqual(result["selected"]["adjusted"],
                             dict(op="minus", ids=self.ids, term="minus(sum(events),count(events))"))
            self.assertEqual(result["selected"]["inverse"],
                             dict(op="minus", ids=self.ids[::-1], term="minus(count(events),sum(events))"))
        self.assertEqual(transfer.compose({"only": (1, 2)}, (2, 4)), [])

    def test_tied_observations_are_not_votes(self):
        # Two distinct implementations give the same total. Every binary fit
        # here has two possible histories, so neither may be selected silently.
        ambiguous = initial(TOTAL, SIZE, "sum(reverse(series))")
        result = transfer.COMPOSER.run(self.api, ambiguous)
        self.assertEqual(result["fits"], dict.fromkeys(self.api["fields"], 2))
        self.assertEqual(result["selected"], {})
        self.assertEqual(result["pairs"], 27)

    def test_direct_fit_precedes_join_and_binding_rejects_swapped_ids(self):
        book = self.activate_child()
        match = transfer.COMPOSER.run(self.api, book)
        self.assertEqual(match["selected"]["adjusted"],
                         dict(op="direct", ids=[stock.identity(CHILD)], term="minus(sum(events),count(events))"))
        pins = runtime.Inputs(self.source, stock=self.active)
        locked = {k: v["term"] for k, v in match["selected"].items()}
        transfer.check(self.api, pins, match, locked, True)
        forged = deepcopy(match)
        forged["selected"]["inverse"]["ids"].reverse()
        with self.assertRaises(Halt):
            transfer.check(self.api, pins, forged, locked, True)
        with self.assertRaises(Halt):
            transfer.check(self.api, pins, match, dict(locked, adjusted="count(events)"), True)

    def install(self, book):
        path = self.plant.root/"candidate.json"
        path.write_bytes(encode(book))
        stock.install(self.plant, path, version(book))
        with self.plant.lock("boundary"):
            return stock.current(self.plant, version(book))

    def activate_child(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.plant = Plant(Path(tmp.name))
        self.active = self.plant.root/"stock.json"
        self.source = self.plant.root/"order.json"
        self.source.write_bytes(encode(dict(request="Summarize signed events.", interface=self.api)))
        parent = self.install(self.stock)
        additions = {stock.identity(CHILD): entry(CHILD, 2, (SIZE, TOTAL))}
        return self.install(stock.edition(parent, additions, version("approve child")))

    def test_withdrawn_child_cannot_be_recreated_from_live_parents(self):
        book = self.activate_child()
        child = stock.identity(CHILD)
        current = self.install(stock.edition(book, {}, version("retire child"), [child]))
        self.assertEqual(set(current["withdrawn"]), {child})
        pins = runtime.Inputs(self.source, stock=self.active)
        result = transfer.COMPOSER.run(self.api, current)
        self.assertEqual(result["candidates"], 2)
        self.assertEqual(result["selected"]["loaded"]["op"], "plus")
        transfer.exclusions(self.api, pins, {"loaded": result["selected"]["loaded"]["term"]})
        # Even when the matcher can reconstruct this exact term without using
        # the retired ID, the subsequent independent exclusion must veto it.
        for term in ("minus(sum(events),count(events))", "plus(minus(sum(events),count(events)),0)"):
            with self.assertRaisesRegex(Halt, "withdrawn recipe"):
                transfer.exclusions(self.api, pins, {"adjusted": term})

    def test_ancestor_withdrawal_invalidates_child_and_old_selection(self):
        book = self.activate_child()
        match = transfer.COMPOSER.run(self.api, book)
        locked = {k: v["term"] for k, v in match["selected"].items()}
        current = self.install(stock.edition(book, {}, version("retire ancestor"), [self.ids[0]]))
        self.assertEqual(set(current["withdrawn"]), {self.ids[0], stock.identity(CHILD)})
        pins = runtime.Inputs(self.source, stock=self.active)
        result = transfer.COMPOSER.run(self.api, current)
        self.assertEqual((result["candidates"], result["pairs"], result["selected"]), (1, 0, {}))
        with self.assertRaises(Halt):
            transfer.check(self.api, pins, match, locked, True)
        with self.assertRaisesRegex(Halt, "withdrawn recipe"):
            transfer.exclusions(self.api, pins, {"loaded": locked["loaded"]})
