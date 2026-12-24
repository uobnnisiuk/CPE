"""Joint review fixtures exercise only the front's reversible vote mapping."""
from copy import deepcopy
from itertools import permutations
from pathlib import Path
from unittest import TestCase

from cpe.folio.allocation import decide
from cpe.plant import Halt, decode, read, version
from cpe_front.joint import cards, expand


def card(ident, *, until=100, offers=None):
    return dict(id=ident, rev=3, pin=version(ident), until=until, fixed={},
                title="読書会", request="資料から引用してください。",
                sources=[dict(id=f"s{i}", origin="案内", text=t)
                         for i, t in enumerate(("日曜開催", "西館", "土曜開催", "東館"), 1)],
                sections=[dict(heading="日程", question="何曜ですか。"),
                          dict(heading="場所", question="会場はどこですか。")],
                offers=offers or [["s1"], ["s2"]])


def group(*items):
    return cards([("client", i) for i in items])


class JointTests(TestCase):
    def test_reverse_order_and_source_numbers(self):
        a, b = card("a", until=2), card("b", until=1)
        b["sections"].reverse()
        b["sources"].reverse()
        for i, s in enumerate(b["sources"], 1):
            s["id"] = f"s{i}"
        b["offers"] = [["s3"], ["s4"]]
        batch, = group(a, b)
        self.assertEqual([m["id"] for m in batch["members"]], ["b", "a"])
        self.assertEqual(batch["sources"], b["sources"])
        self.assertEqual(batch["checks"][0]["source"], "s3")
        self.assertEqual(batch["checks"][0]["uses"],
                         [dict(order=1, section=1, source="s3"), dict(order=2, section=2, source="s2")])
        self.assertEqual(expand(batch, [True, False]), [[[True], [False]], [[False], [True]]])

    def test_alternates_preserve_rank_and_separate_outcomes(self):
        a, b = card("a"), card("b", offers=[["s3", "s1"], ["s4"]])
        batch, = group(a, b)
        self.assertEqual(len(batch["checks"]), 4)
        votes = expand(batch, [r["source"] in ("s1", "s2") for r in batch["checks"]])
        self.assertEqual(votes, [[[True], [True]], [[False, True], [False]]])
        for case, flags, expected in zip((a, b), votes, (["s1", "s2"], None), strict=True):
            receipt = decide(dict(case, principal="client", seal=case["pin"]), "examiner", flags)
            self.assertEqual(receipt["chosen"], expected)
        a["offers"][0] = ["s1", "s3"]
        self.assertEqual(group(a, b), [])

    def test_disjoint_earliest_then_most_shared_then_id(self):
        cases = (card("z", until=1), card("a", offers=[["s1"], ["s4"]]), card("c"), card("b"))
        for order in permutations(cases):
            self.assertEqual([[m["id"] for m in b["members"]] for b in group(*order)],
                             [["z", "b"], ["a", "c"]])

    def test_scope_and_exclusivity(self):
        a, b = card("a"), card("b")
        self.assertEqual(cards([("alice", a), ("bob", b)]), [])
        self.assertEqual(group(a, b, deepcopy(a)), [])
        for patch in (dict(title="異なる"), dict(request="改訂"), dict(pairs=["甲", "乙"]),
                      dict(fixed={"q1": {"id": "s1"}}), dict(offers=[["s1"], ["s1"]]),
                      dict(offers=[["s3"], ["s4"]]), dict(offers=[["s1"], ["s5"]])):
            self.assertEqual(group(a, dict(b, **patch)), [])
        for field in ("id", "origin", "text"):
            changed = deepcopy(b)
            changed["sources"][-1][field] = "s1"
            self.assertEqual(group(a, changed), [])
        for field in ("heading", "question"):
            changed = deepcopy(b)
            changed["sections"][0][field] += "改"
            self.assertEqual(len(group(a, changed)[0]["checks"]), 3)

    def test_context_dependent_questions_stay_separate(self):
        for phrase in ("前問と同じですか", "上記の案は", "資料２は", "Ｓ１を参照", "See source #2",
                       "末尾の資料は何を定めていますか。", "先頭は", "冒頭の取り決めは", "直前と同様か"):
            a, b = card("a"), card("b")
            for c in (a, b):
                c["sections"][0]["question"] = phrase
            self.assertEqual(group(a, b), [])

    def test_exact_seal_and_strict_votes(self):
        batch, = group(card("a"), card("b"))
        for invalid in (None, [], [True], [True]*3, (True, False), [False, 1], ["yes", True]):
            with self.assertRaises(Halt):
                expand(batch, invalid)
        for field, value in (("members", {"rev": 5}), ("checks", {"heading": "変更"}),
                             ("sources", {"origin": "変更"})):
            changed = deepcopy(batch)
            changed[field][0].update(value)
            with self.assertRaises(Halt):
                expand(changed, [True, True])

    def test_public_reordered_corpus_is_eligible(self):
        base = Path(__file__).resolve().parents[1]/"examples/e33"
        a, b = (dict(card(k), **decode(read(base/f"captions-{k}.json"))) for k in ("first", "remix"))
        # Synthetic candidate IDs only. No claim about suitability or model behavior.
        a["offers"] = [[f"s{i}"] for i in range(1, 5)]
        b["offers"] = [["s4"], ["s10"], ["s9"], ["s2"], ["s3"]]
        batch, = group(a, b)
        self.assertEqual(sum(len(r["uses"]) == 2 for r in batch["checks"]), 3)
