import unittest
from types import SimpleNamespace
from cpe.plant import encode
from cpe.studio import pattern, tables
from cpe.studio.desk import Desk


class PatternTest(unittest.TestCase):
    def setUp(self):
        self.order = dict(kind="investigation", request="Compare",
                          files={"items.csv":"k,n\n"+"A,6\n"*7+"B,5\n",
                                 "rates.csv":"k,p\nA,2\nB,3\n"})
        self.base = "SELECT i.k AS label, i.n * r.p AS cost FROM items i JOIN rates r ON i.k=r.k"
        self.plan = dict(grain="item",sql=self.base)
        self.parts = dict(method="totals",columns="label, sum(cost) AS total",
                          tail="GROUP BY label ORDER BY total DESC")
        self.cell = SimpleNamespace(inference_limits=dict(calls=12,tokens=36000,tools=10,output=8000),
            totals=dict(calls=0,tools=0,input_tokens=0,output_tokens=0),
            tool=lambda who,spec,order,query:tables.run(order,"sql",query))

    def attempt(self, *messages):
        answers = iter(messages)
        self.ws = Desk()
        return pattern.attempt(self.cell,self.order,"brief",self.ws,"",
                               lambda *a:encode(next(answers)).decode(),
                               lambda name,who,call,context:call())

    def test_sample_not_reused_as_population(self):
        key,_ = self.attempt(self.plan, self.parts)
        self.assertEqual(len(self.ws.history[0]["observation"]["observation"]["rows"]),5)
        table = tables.retrieve(self.order, self.ws.observations[key], self.ws.available()[key])
        self.assertEqual(table["rows"], [["A",84],["B",15]])
        self.assertNotIn("LIMIT", self.ws.observations[key]["data"]["program"])

    def test_retry_keeps_working_object(self):
        key,_ = self.attempt(self.plan, dict(self.parts,columns="missing"), self.parts)
        self.assertEqual(key,"m2")
        self.assertEqual(list(self.ws.available()),["m2"])
        reductions = [r["detail"]["preview"] for r in self.ws.history if r["operation"]=="reduce"]
        self.assertEqual(reductions,[self.ws.history[0]["observation"]["ref"]]*2)

    def test_late_first_match(self):
        self.order["files"]["rates.csv"] = "k,p\nB,3\n"
        sql = self.base.replace(" JOIN"," LEFT JOIN").replace("r.p AS","coalesce(r.p,1) AS")
        key,_ = self.attempt(dict(self.plan,sql=sql), self.parts)
        sample = self.ws.history[0]["observation"]["observation"]
        self.assertEqual(sample["status"], "inconclusive")
        self.assertEqual(self.ws.observations[key]["data"]["result"]["rows"], [["A",42],["B",15]])
        self.assertEqual(pattern.view(sample,1)["omitted"], 5)

    def test_unqualified(self):
        for sql in ("DROP TABLE items","SELECT bogus FROM items",self.base+" LIMIT 4"):
            self.assertIsNone(self.attempt(dict(self.plan,sql=sql))[0])
            self.assertFalse(self.ws.available())
        self.assertIsNone(self.attempt(self.plan,dict(self.parts,columns="REBUILD"))[0])
        self.assertFalse(self.ws.available())
        for tail in ("FROM other","UNION SELECT 1","; DELETE","GROUP BY label --"):
            self.assertIsNone(pattern.build(dict(self.parts,tail=tail),self.base))
