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

    def test_projection_keeps_pairs_complete(self):
        rows = grounds.axis("k,n,m\nA,1,5\n", "difference 4.00.")
        self.assertEqual(len(rows["reported_differences"]),1)
        view = semantic.evidence_view(rows, ["reported_differences"], 20)
        self.assertEqual(view,rows["scope"])

    def test_draft_conditioned_retrieval_retires_with_old_version(self):
        from types import SimpleNamespace
        from cpe.studio.session import Workspace
        order = dict(kind="writing",request="Outline",files={"a.md":"Winter only."})
        old = "Summer. [a.md]\nB. [a.md]\n"
        ws = Workspace()
        passed = dict(verdict="Pass")
        ws.save(old,passed)
        cell = SimpleNamespace(mode="revisit",inference_limits=dict(calls=5,tools=5,output=2000,tokens=9999),
                               totals=dict(calls=0,tools=0,output_tokens=0,input_tokens=0,
                                           plan_calls=0,repairs=0),
                               plan_ceiling=4, log=SimpleNamespace(send=lambda *a,**kw:None),
                               tool=lambda role,spec,*args: grounds.search(*args))
        def review(check):
            m = dict(current=old,first=old,workspace=ws.__dict__,terminal="checked", diagnostic=passed)
            return semantic.revisit(cell,order,m,lambda *_: '{"unit":"1","reason":"season",'
                                    '"action":"revise","revision":"Winter. [a.md]"}',
                                    lambda op,role,fn,context:fn(),lambda text:check)
        self.assertEqual(review(dict(verdict="Fail"))["current"],old)
        material = review(passed)
        self.assertEqual(material["current"],old.replace("Summer","Winter"))
        self.assertEqual(ws.shelf["v1"],old)
        g = Lineage(**material["reasoning"]["graph"])
        g.check()
        for ref,row in g.nodes.items():
            if row["kind"] in ("interpretation","observation"):
                with self.assertRaises(Halt):
                    g.get(ref)
            if row["kind"]=="attachment":
                g.get(ref)
        with self.assertRaisesRegex(Halt,"stale work"):
            review(passed)
