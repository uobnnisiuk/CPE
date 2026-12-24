from unittest import TestCase
from cpe.plant import Halt, decode, encode, version
from cpe.studio import grounds, semantic
from cpe.studio.lineage import Lineage


class Evidence(TestCase):
    def test_retraction_closure_and_tamper(self):
        g = Lineage()
        a = g.put("record","a",scope="sample")
        b = g.put("record","b",scope="sample")
        v = g.put("view","v",[a],scope="one calculation")
        c = g.put("claim","c",[b,v],scope="proposal")
        g.withdraw(a,"replaced")
        restored = Lineage(**decode(encode(g.__dict__)))
        restored.check()
        for n in a,v,c:
            with self.assertRaises(Halt):
                restored.get(n)
        with self.assertRaises(Halt):
            restored.put("claim","another",[c],scope="draft")
        self.assertEqual(restored.get(b)["value"],"b")
        restored.withdrawals[0]["affected"].pop()
        with self.assertRaises(Halt):
            restored.check()
        g.nodes[b]["scope"]="all"
        with self.assertRaises(Halt):
            g.get(b)

    def test_same_number_two_relations(self):
        pairs = grounds.axis("k,cost,paid\nA,9,5\nB,5,3\n", "difference 4.")
        self.assertEqual(len({r["axis"] for r in pairs["reported_differences"]}),2)
        self.assertEqual(pairs["other_within_row"][0]["difference"],"2")
        with self.assertRaises(Halt):
            grounds.axis("a,b\nc\n","3")

    def test_bm25_returns_source_text_only(self):
        docs = {"a.md":"First. Apply at noon. But not on Fridays.", "b.md":"On Fridays call."}
        query = """ " Fridays OR x MATCH * """
        hits = grounds.search({"files":docs},query)["hits"]
        self.assertEqual({h["file"] for h in hits},set(docs))
        for row in hits:
            text=docs[row["file"]]
            self.assertEqual(row["source"],version(text))
            self.assertTrue(text[row["offset"]:].startswith(row["quote"]))

    def test_local_edit(self):
        order = "One thing.  Another, 2.5! Yes.\n"
        self.assertEqual(semantic.replace_part("investigation",order,dict(unit="2",revision="Two.")),
                         "One thing.  Two. Yes.\n")
        with self.assertRaises(Halt):
            semantic.replace_part("writing",order,dict(unit="1",revision="One\nTwo"))
        with self.assertRaises(Halt):
            semantic.replace_part("writing",order,dict(unit="4",revision="No."))

    def test_no_privileged_reviewer(self):
        def infer(*_):
            return '{"action":"revise","reason":"x","unit":"1","revision":"y","ship":true}'
        self.assertIsNone(semantic.conflict({"kind":"writing"},"", "Quote.", "", infer))
        self.assertEqual(grounds.AXES.roles,frozenset({"L1"}))
        self.assertNotEqual(grounds.INDEX.spec.domain,"independent")
