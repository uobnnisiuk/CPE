import unittest

from cpe.plant import Halt, encode, version
from cpe.studio import edits, bench, differential


class TestEdits(unittest.TestCase):
    def setUp(self):
        self.old = """def f(xs):
    out=[]
    for x in xs:
        out.append(x * 2)
    return out
"""
        self.order = dict(kind="maintenance", request="double nonnegatives",
                          files={"module.py":self.old, "terms.md":"keep all nonnegative values"},
                          examples=[dict(args=[[-1,0]],expected=[0])])

    def test_branch(self):
        draft = """def f(xs):
    count=0
    for x in xs:
        if x==0:
            continue
        else:
            x=x+1
        count+=1
    return count
"""
        candidates = edits.moves(draft)
        self.assertEqual(len(candidates),2)
        self.assertEqual(candidates,edits.moves(draft))
        self.assertFalse(edits.moves("def f("))
        self.assertNotEqual(candidates["m1"]["source"],candidates["m2"]["source"])
        self.assertNotEqual(candidates["m1"]["when"],candidates["m2"]["when"])

    def test_order_of_evidence(self):
        draft = """def f(xs):
    out=[]
    for x in xs:
        if x>=0:
            out.append(x * 3)
    return out
"""
        # First positive difference is away from a requested change.
        result = differential.contrast(self.order,draft,self.old,[[1]])
        options = bench.options(self.old,draft)
        report = edits.trial(self.order,draft,result)
        self.assertEqual(list(edits.winners(options,report)),["p1"])
        def nominate(node,role,context,limit):
            self.assertIn("restored",context["text"])
            return encode(dict(edit="p1",reason="keep formula")).decode()
        choice = edits.decide("brief",draft,options,report,nominate)
        self.assertEqual(choice["difference"]["input"],[1])
        with self.assertRaises(Halt):
            edits.trial(self.order,draft+" ",result)
        report["trials"]["p1"]["candidate"] = version("wrong")
        with self.assertRaises(Halt):
            edits.winners(options,report)

    def test_unconfirmed_not_a_winner(self):
        # The reference may be wrong. Restoring an intended change cannot pass the incident.
        draft = "def f(xs):\n    return [1]\n"
        self.assertFalse(edits.moves(draft))
        self.assertFalse(edits.winners({},dict(trials={})))
        self.assertIsNone(edits.decide("x",draft,{},dict(trials={}),lambda *a:self.fail()))
