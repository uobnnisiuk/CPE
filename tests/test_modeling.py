import json
import unittest
from unittest.mock import patch

from cross_modeling import controls

import test_e107 as lab
from cpe.plant import Halt, version
from cpe.studio import modeling, runtime, tables

ORDER = dict(kind="argument",request="Describe.",
             files={"a.md":"item,n\nblue,3\nred,4\n", "b.md":"item,m\nred,10\nblue,15\n",
                    "memo.md":"Short memo."})
SQL = "sum(n*m) AS total FROM a JOIN b ON a.item=b.item"
PYTHON = "    return [['n'], [sum(x['n'] for x in data['a'])]]"
NEW = "I used the figures from the available records to make a useful decision about the next step."


def choose(method):
    return json.dumps(dict(question="Calculate.",method=method))


def check(decision):
    return json.dumps(dict(issue="Review.",decision=decision))


def nodes(data,kind):
    return [n["value"] for n in data["trial_graph"]["nodes"].values() if n["kind"]==kind]


class Tables(unittest.TestCase):
    produce = lab.LabIntegration.produce

    @patch("cross_modeling.trial")
    def test_incomplete_replay_never_runs(self, trial):
        for data in (None,{},dict(samples=None),dict(samples={"a":None}),
                     dict(samples={"a":{"events":[],"wall_ns":1}})):
            with self.subTest(data=data), self.assertRaises(Halt):
                controls(b"",data)
        trial.assert_not_called()

    def test_view_preserves_sources(self):
        sample = {"note.md":"One, two.\nWho, where.", "x.md":'uid,title\n01,"Text, quoted"'}
        view = modeling.attachment_view(dict(ORDER,files=sample))
        self.assertEqual(view["files"], {"note.md":sample["note.md"],"x.csv":sample["x.md"]})
        self.assertEqual(tables.catalog(view)["x"]["rows"],[["01","Text, quoted"]])
        self.assertIsNone(modeling.attachment_view(dict(ORDER,files={"x.md":"Title\n1,2"})))
        self.assertIsNone(modeling.attachment_view(dict(ORDER,files={"sources.md":"a,b\n1,2"})))

    def test_original_order_and_direct(self):
        direct,stats=self.produce("modeling",[lab.ANSWER,choose("direct"),lab.command("finish")],ORDER)
        self.assertEqual(stats["calls"],3)
        self.assertEqual(direct["first"],direct["current"])
        self.assertEqual(runtime.allocation("openlab"),runtime.allocation("modeling"))
        self.assertEqual(runtime.allocation("catalog"),runtime.allocation("modeling"))
        with self.assertRaises(Halt):
            self.produce("modeling",[lab.GOOD])

    def test_matched_tools(self):
        for mode in ("catalog","modeling"):
            middle = [lab.command("sql"),SQL,lab.command("rewrite")] if mode=="catalog" else [
                        choose("sql"),SQL,check("apply")]
            d,s=self.produce(mode,[lab.ANSWER,*middle,NEW,lab.command("finish")],ORDER)
            self.assertEqual(d["current"], NEW+"\n")
            row, = nodes(d,"table-trial")
            self.assertEqual(row["g1"],version(ORDER))
            self.assertTrue(row["stable"])
            self.assertEqual(row["entry"]["data"]["result"]["rows"],[[85]])
            self.assertEqual(s["tools"],5)
            self.assertIn("85", self.messages[4])
            if mode=="modeling":
                self.assertNotIn(lab.ANSWER,self.messages[4])
                self.assertEqual(len(nodes(d,"model-return")),1)

    def test_alternative_measurement_and_termination(self):
        d,s=self.produce("modeling",[lab.ANSWER,choose("sql"),"bogus FROM a",check("python"),
                                     PYTHON,NEW,lab.command("finish")],ORDER)
        records=nodes(d,"table-trial")
        self.assertEqual(s["tools"],7)
        self.assertIn("no such column",self.messages[4])
        self.assertNotIn("bogus",self.messages[5])
        self.assertIn('[[7]]',self.messages[5])
        self.assertCountEqual([r["entry"]["data"]["method"] for r in records], ["sql","python"])

    def test_optional_relational_route_with_same_tools(self):
        self.assertEqual(runtime.allocation("catalog"),runtime.allocation("relational"))
        direct,s=self.produce("relational",[lab.ANSWER,choose("direct"),lab.command("finish")],ORDER)
        self.assertEqual(direct["current"],direct["first"])
        self.assertFalse(nodes(direct,"table-trial"))
        d,s=self.produce("relational",[lab.ANSWER,choose("sql"),SQL,check("apply"),NEW,
                                       lab.command("finish")],ORDER)
        self.assertEqual(d["current"],NEW+"\n")
        self.assertIn('[[85]]',self.messages[4])
        d,s=self.produce("relational",[lab.ANSWER,choose("sql"),"nothing FROM b",check("python"),
                                       PYTHON,NEW,lab.command("finish")],ORDER)
        self.assertIn('[[7]]',self.messages[5])
        self.assertEqual(s["tools"],7)

    def test_unrelated_query_never_transferred(self):
        for code in ("700","* FROM sqlite_master","1; DROP TABLE a"):
            d,s=self.produce("modeling",[lab.ANSWER,choose("sql"),code,check("drop"),
                                         lab.command("finish")],ORDER)
            self.assertFalse(nodes(d,"model-return"))
            self.assertNotIn('"apply"', self.messages[3])
            self.assertEqual(d["first"],d["current"])
            self.assertFalse(nodes(d,"table-trial")[0]["entry"]["data"]["result"]["status"]=="sensitive")

    def test_unstructured_experiment(self):
        d,s=self.produce("modeling",[lab.ANSWER,choose("probe"),"    return 341*73",
                          check("apply"),NEW,lab.command("finish")],dict(ORDER,files={"x.md":"Note."}))
        self.assertIn(str(341*73),self.messages[4])
        self.assertEqual(s["tools"],4)
        self.assertEqual(len(nodes(d,"measurement")),1)

    def test_only_observed_table_may_reopen_declined_measurement(self):
        self.assertEqual(runtime.allocation("relational"),runtime.allocation("carry"))
        for mode,code,reopen in (("relational",SQL,False),("carry",SQL,True),("carry","1",False)):
            replies = [lab.ANSWER,choose("sql"),code,check("drop")]
            d,s=self.produce(mode,replies+([NEW] if reopen else [])+[lab.command("finish")],ORDER)
            self.assertEqual(d["current"]==NEW+"\n",reopen)
            self.assertEqual(len(nodes(d,"model-return")),int(reopen))
            self.assertEqual(nodes(d,"model-review")[0]["review"]["decision"],"drop")
            if reopen:
                self.assertIn('[[85]]',self.messages[4])
                self.assertNotIn(lab.ANSWER,self.messages[4])
                self.assertNotIn("Review.",self.messages[4])
