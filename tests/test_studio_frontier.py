"""Control and provenance tests. Synthetic responses have no standing as production."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from cpe.plant import Halt, version
from cpe.studio import frontier, instruments as io, iterations, prototypes, runtime
from cpe.studio.lineage import Lineage


class WorkDiscovery(unittest.TestCase):
    order = dict(kind="writing", request="Discuss scope", files={
        "a.md":"An announcement covers the new display in the central gallery.",
        "b.md":"The shorter opening hours apply only on the first day of each month.",
        "c.md":"Groups must reserve their visits at the visitor desk before arriving. Walk-ins are welcome for individuals."})
    original = io.compact(dict(passages=list(order["files"].values())[:2]))
    plan = dict(action="new", question="What limits apply?",method="Read the policy.")

    def test_only_use_selected_order_scoped_passages(self):
        new, add = frontier.review(self.order,self.plan,self.original,
                                   lambda *a:'{"add":["r2","r2"]}')
        self.assertEqual(len(add),1)
        self.assertEqual(add[0]["file"],"c.md")
        facts = prototypes.experiment(self.order,new)["payload"]
        self.assertEqual(facts["s3"]["quote"],"Walk-ins are welcome for individuals.")
        self.assertGreater(facts["s3"]["offset"],0)
        for reply in ('{"add":["r7"]}', '{"add":["r2",true]}', '{"add":[]}', "garbage"):
            result = frontier.review(self.order,self.plan,self.original,lambda *a:reply)
            self.assertEqual(result,(self.original,[]))

    def test_keep_current_and_last_experiment_separate(self):
        g = Lineage()
        report = prototypes.experiment(self.order,self.original)
        proto = g.put("prototype",self.original,scope="working")
        evidence = g.put("measurement",report,[proto],scope="these sources")
        lease = g.put("lease",evidence,[evidence],scope="temporary")
        first = dict(number=1,screen=dict(verdict="Pass"),text="Kept. [a.md]")
        new = dict(number=2,text="Rejected. [b.md]",selected=1,repeat=False,
                   development=dict(lease=lease,origin=evidence,finding=self.plan))
        view = frontier.state(self.order,[first,new],g)
        self.assertFalse(view["last_selected"])
        self.assertEqual(view["draft"],first["text"])
        self.assertEqual(view["uncited"],["b.md","c.md"])
        self.assertIn("b.md",view["observed"])
        with self.assertRaises(Halt):
            frontier.state(dict(self.order,request="Incompatible"),[first,new],g)
        g.withdraw(lease,"inactive")
        with self.assertRaises(Halt):
            frontier.state(self.order,[first,new],g)
        new["development"]["lease"] = None
        self.assertNotIn("observed",frontier.state(self.order,[first,new],g))

    def test_multiple_citations_without_authority(self):
        report = prototypes.experiment(self.order,self.original)
        asset = dict(report=report,program=self.original)
        a = dict(sentence="One.",sources=["s2","s1"])
        b = dict(sentence="Two.",sources=["s2"])
        def join(second):
            return frontier.write(self.order,asset,
                lambda *args:io.compact(dict(lines=[a,second])),"")
        self.assertEqual(join(b)[:2],("One. [b.md] [a.md]\nTwo. [b.md]",["s2","s1","s2"]))
        for bad in (dict(b,sentence="Forged. [c.md]"),dict(b,sources=["s3"]),
                    dict(b,sources=["s1"],approve=True),dict(b,sources=[[1]])):
            with self.assertRaises(prototypes.BadLink):
                join(bad)
        report["contract"] = version({})
        with self.assertRaises(Halt):
            join(b)

    def test_stop_is_not_an_approval(self):
        for index,verdict in [(1,"Pass"),(2,"Fail"),(2,"Pass")]:
            row = dict(number=1,screen=dict(verdict=verdict),text="Test",selected=1,repeat=False)
            goal, _ = frontier.plan(self.order,[row]*index,Lineage(),
                                     lambda *a:io.compact(dict(self.plan,action="finish")))
            self.assertEqual(goal["action"],"finish" if index==2 and verdict=="Pass" else "new")

    def test_followup_composed_and_stopped(self):
        cell = SimpleNamespace(mode="frontier",log=Mock(),inference_limits=runtime.LARGE,
            totals=dict(calls=0,tools=0,input_tokens=0,output_tokens=0,repairs=0))
        cell.tool = lambda role,device,*args:prototypes.experiment(*args)
        product = io.compact(dict(lines=[
            dict(sentence=q.split(". ")[0]+".",sources=["s"+str(i)])
            for i,q in enumerate(self.order["files"].values(),1)]))
        answers = iter([("draft","Invalid."),("scope",io.compact(self.plan)),
                        ("extract",self.original),("reopen",'{"add":["r1"]}'),
                        ("compose_lines",product),("scope",io.compact(dict(self.plan,action="finish")))])
        def infer(name,*args):
            expected,response = next(answers)
            self.assertEqual(name,expected)
            cell.totals["calls"] += 1
            return response
        data = iterations.run(cell,self.order,infer,lambda a,b,f,d:f(),lambda t:io.incident(self.order,t))
        self.assertEqual(data["terminal"],"submit")
        self.assertEqual(len(data["attempts"]),2)
        self.assertIn("[c.md]",data["current"])
        self.assertEqual(data["workspace"]["history"][-1]["operation"],"stop")
        self.assertEqual(runtime.allocation("frontier"),runtime.allocation("spacious"))
        Lineage(**data["trial_graph"]).check()
