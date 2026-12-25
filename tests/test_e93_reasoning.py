"""Synthetic disagreements. No evaluation examples or weights."""
import json
from types import SimpleNamespace
import unittest

from cpe.plant import Halt, version
from cpe.studio import prototypes, reasoning
from cpe.studio.lineage import Lineage


class CrossCheck(unittest.TestCase):
    def execute(self, mode="recount", expr="3 * 2", applies=("q1","q3")):
        graph = Lineage()
        order = dict(kind="argument",request="Answer the questions.",files={"note.md":"Given a pair."})
        root = graph.put("order",version(order),scope="fixed")
        captured = []
        def infer(node,role,msg,size):
            self.assertEqual(role,"L1")
            captured.append((node,msg["text"]))
            if node=="questions":
                return json.dumps(dict(jobs=["First?","Second?","Third?"]))
            if node=="estimate":
                return json.dumps(dict(quantity="total",unit="items",rule="old approach",prediction=5,
                                       applies=list(applies)))
            if node=="derive":
                return json.dumps(dict(steps=[dict(name="z",expression=expr)]))
            self.assertEqual(node,"reason")
            return "Piece "+str(len(captured))+"."
        def tool(role,need,o,prog):
            self.assertEqual((role,need,o),("L1",prototypes.DEVICE.spec,order))
            return prototypes.experiment(o,prog)
        cell = SimpleNamespace(mode=mode,tool=tool)
        body,msg,record = reasoning.develop(cell,order,[{}],None,graph,root,infer,
                                            lambda action,role,fn,evidence:fn())
        graph.check()
        self.assertEqual(body,"\n".join(graph.get(r)["value"]["text"].strip()
                         for r in msg["slots"].values())+"\n")
        return graph,captured,record["finding"],msg["slots"]

    def test_changed_prefix(self):
        g,calls,plan,new = self.execute()
        self.assertEqual(plan["status"],"disagreement")
        self.assertEqual(g.get(plan["measurement"])["value"]["runs"],2)
        self.assertEqual(plan["original"]["q2"],new["q2"])
        for key in ("q1","q3"):
            with self.assertRaises(Halt):
                g.get(plan["original"][key])
            self.assertIn(plan["reconsider"],g.get(new[key])["parents"])
        self.assertIn("old approach",calls[2][1])
        for i in (3,5,6,7):
            self.assertNotIn("old approach",calls[i][1])
        self.assertNotIn("prediction",calls[5][1])
        self.assertIn("observations",calls[-1][1])

    def test_reopen_only_on_disagreement(self):
        for expr,status in (("2 + 3","agreement"),("6","no calculation"),
                            ("unknown + 2","unavailable"),("1 / 0","unavailable")):
            g,_,plan,slots = self.execute(expr=expr)
            self.assertEqual(plan["status"],status)
            self.assertEqual(plan["original"],slots)
            self.assertFalse(g.withdrawals)

    def test_control_and_no_target(self):
        for kw,status in ((dict(mode="deduce"),"proposed"),(dict(applies=[]),"unshared")):
            g,calls,plan,slots = self.execute(**kw)
            self.assertEqual(plan["status"],status)
            self.assertNotIn("derive",[x[0] for x in calls])
            self.assertFalse(g.withdrawals)
