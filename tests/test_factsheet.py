import json
import unittest

import test_e107 as lab
from test_modeling import ORDER, choose, check, nodes
from cpe.plant import Halt
from cpe.studio import factsheet, tables, runtime


def plan(use,decision="compose"):
    return json.dumps(dict(use=use,combine="Connect the supplied conditions.",decision=decision))


class Evidence(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_mixed_projection(self):
        replies = [lab.ANSWER,choose("sql"),"'prior' AS r, SUM(n) AS n, 14 AS k FROM a",
                   check("drop"),plan("v1"),"The measured quantity is @@v1 and that value "
                   "is only for the rows in the first attachment.",lab.command("finish")]
        d,stats=self.produce("composefacts",replies,ORDER)
        self.assertEqual(runtime.allocation("carry"),runtime.allocation("composefacts"))
        self.assertEqual(stats["calls"],7)
        self.assertIn("is 7 and",d["current"])
        self.assertNotIn("prior",self.messages[5])
        self.assertNotIn(lab.ANSWER,self.messages[5])
        self.assertEqual(nodes(d,"fragments")[0]["withheld"],[0,2])
        self.assertEqual(nodes(d,"assembly-use")[0]["substitutions"],["v1"])

    def test_removal_not_a_row_witness(self):
        view=factsheet.modeling.attachment_view(ORDER)
        res=tables.run(view,"sql","SELECT 1 AS example, n FROM a")
        self.assertEqual(res["projections"]["a"],[None,None])
        res=tables.run(view,"sql","SELECT sum(n), 0*count(*) FROM a")
        self.assertEqual(res["projections"]["a"],[True,False])

    def test_sources_recombine_and_fallback(self):
        order=dict(ORDER,files={"aa.md":"A very short line.\nA corrected line.",
                                "bb.md":"Our final line."})
        for selection,output in (("v2 v3","@@v2 We can still deliver the product within the specified range. @@v3"),
                                 ("v1","@@v3 should not be inserted here.")):
            d,s=self.produce("composefacts",[lab.ANSWER,choose("direct"),plan(selection),
                                 output,lab.command("finish")],order)
            if selection=="v1":
                self.assertEqual(d["current"],d["first"])
                self.assertTrue(nodes(d,"discard"))
            else:
                self.assertIn("corrected line",d["current"])
                self.assertIn("final line",d["current"])
        for msg in (plan("v99"),plan("v1","keep")):
            d,s=self.produce("composefacts",[lab.ANSWER,choose("direct"),msg,lab.command("finish")],order)
            self.assertFalse(nodes(d,"assembly-use"))

    def test_template_is_closed(self):
        for text in ["@@missing", "@@{x.y}", "@@x", "@@"]:
            with self.assertRaises(Halt):
                factsheet.render(text,{"x":{"value":"@@secret"}},ORDER)
