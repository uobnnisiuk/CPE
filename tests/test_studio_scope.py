import unittest
from cpe.plant import Halt
from cpe.studio import desk, field, scope, tables


class ScopedWork(unittest.TestCase):
    def test_coverage_preserves_source_and_equipment(self):
        from cpe.studio import runtime
        brief = "Compare all categories.\nSeparate criterion.\nOriginal source"
        self.assertEqual(field.measurement_brief("prior", brief), brief)
        message = field.measurement_brief("coverage", brief)
        self.assertTrue(message.endswith(brief))
        self.assertGreater(len(message), len(brief))
        self.assertEqual(runtime.allocation("prior"), runtime.allocation("coverage"))
        self.assertEqual(runtime.installation("prior"), runtime.installation("coverage"))

    def test_distinct_contracts(self):
        args = scope.request("request", desk.Desk(), "propose")
        response = scope.writer("write")
        self.assertEqual(args["schema"]["required"], ["goal", "sql"])
        self.assertEqual(response["schema"]["required"], ["report"])
        self.assertEqual(scope.paragraph('{"report":"x"}'), "x")
        self.assertEqual(scope.argument('{"goal":"what","sql":" SELECT 1 " }'), ("what","SELECT 1"))
        for data in ('{}','{"goal": "y", "sql":"", "permit":1}', '{"sql":false,"goal":"x"}',
                     '{"goal":"<|end","sql":"SELECT 1"}','{"report":"x"}'):
            with self.assertRaises(Halt):
                scope.argument(data)
        for data in ('{}','{"report":1}', '{"report":"x","report":"y"}','{"report":"x","table":"other"}'):
            with self.assertRaises(Halt):
                scope.paragraph(data)

    def test_tool_diagnostic_not_failed_draft(self):
        ws = desk.Desk()
        order = dict(kind="investigation", request="count", files={"d.csv":"t\na\nb\n"})
        _, program = scope.argument('{"goal":"count","sql":"DELETE FROM d"}')
        response = tables.run(order, "sql", program)
        self.assertEqual(response["status"], "invalid")
        ws.save_probe(order, "sql", program, "hypothesis", response)
        msg = scope.request("count", ws, "retry")["text"]
        self.assertNotIn("DELETE FROM d", msg)
        self.assertIn("invalid", msg)
        self.assertNotIn("hypothesis", msg)

    def test_operands_stay_together_and_advice_has_no_authority(self):
        data = dict(kind="investigation", request="compare", files={"d.csv":"label,n\nA,9\nB,3\n"})
        program = "SELECT label,n FROM d"
        observation = tables.run(data,"sql",program)
        record = tables.record(data, "sql", program, "assume 12", observation)
        text = field.handoff(field.relations(data, record, record["ref"]))
        self.assertIn("n: row 1 (A) = 9 minus row 2 (B) = 3 gives 6", text)
        self.assertNotIn("assume", text)

    def test_real_dispatch_boundary_for_each_writer(self):
        from types import SimpleNamespace
        from cpe.plant import decode, encode
        order = dict(kind="investigation", request="compare", files={"d.csv":"label,n\nA,9\nB,3\n"})
        program = "SELECT label,n FROM d"
        result = tables.run(order, "sql", program)
        text = "The following report summarizes observations in the original table. " * 6
        for mode in desk.MODES:
            ws = desk.Desk()
            ws.save_probe(order, "sql", program, "count", result)
            def infer(action, role, message, limit):
                self.assertEqual(message["format"], "json" if mode in ("lens", "split", "revisit", "stress", "pattern", "coverage", "measures") else "text")
                return encode(dict(report=text)).decode() if mode in ("lens", "split", "revisit", "stress", "pattern", "coverage", "measures") else text
            desk.compose(
                SimpleNamespace(mode=mode), order, ws, "m1", "request", infer, tables.diagnosis)
            self.assertTrue(ws.ready)
            self.assertEqual(decode(ws.shelf["v1"].encode())["report.txt"].strip(), text.strip())


class AdditiveReport(unittest.TestCase):
    def test_populations_and_identifiers(self):
        from cpe.plant import encode
        order = dict(kind="investigation", request="compare",
                     files={"t.csv":"who,batch,x,y\nA,1,2,0\nB,1,2,1\nA,2,1,1\nB,2,0,0\n"})
        spec = tables.catalog(order)["t"]
        def query(**changes):
            values = dict(group_by="who", count_name="n", total_name="total", sum_fields="x,y",
                          peers="batch", test_fields="x", count_when="maximum")
            values.update(changes)
            return scope.aggregate(encode(values).decode(), "t", spec)[1]
        self.assertEqual(sorted(tables.run(order,"sql",query())["rows"]), [["A",2,4],["B",1,3]])
        self.assertEqual(sorted(tables.run(order,"sql",query(peers="", test_fields="x,y",
                         count_when="all_nonzero"))["rows"]), [["A",1,4],["B",1,3]])
        for bad in (dict(test_fields="who"),dict(peers="batch,batch"),dict(sum_fields=""),
                    dict(count_name='x" FROM t'),dict(total_name="N"),dict(group_by="bad"),
                    dict(count_when="subquery"),dict(peers="1=1"),dict(unknown="extra")):
            with self.assertRaises(Halt):
                query(**bad)

    def test_one_preflight_correction_never_catches_equipment_errors(self):
        from cpe.plant import encode
        from unittest.mock import Mock
        spec = dict(columns=["id","v"],types=["text","int"])
        good = dict(group_by="id",count_name="n",count_when="all_zero",test_fields="v",
                    peers="",total_name="total",sum_fields="v")
        ok = encode(good).decode()
        wrong = encode(dict(good, test_fields="total")).decode()
        for replies, count in (([ok],1),([wrong,ok],2),([wrong,wrong],2),([Halt("stop")],1)):
            infer = Mock(side_effect=replies)
            if replies[-1] == ok:
                self.assertEqual(scope.commission("source","t",spec,infer), scope.aggregate(ok,"t",spec))
            else:
                with self.assertRaises(Halt):
                    scope.commission("source","t",spec,infer)
            self.assertEqual(infer.call_count, count)
            self.assertEqual(infer.call_args_list[0].args[2],scope.measures("source",spec["columns"]))

    def test_numeric_handoff_is_complete_or_omitted(self):
        def supplement(raw):
            return desk.source_rows(dict(kind="investigation", request="compare", files={"t.csv":raw}))
        self.assertIn('[["x","y"],[1,2],[3,4]]', supplement("x,y\n1,2\n3,4\n"))
        self.assertEqual(supplement("x\n1\ntext\n"), "")
        self.assertEqual(supplement("x\n"+"1\n"*33), "")
        self.assertEqual(supplement("x,y\n"+"123456789012,123456789012\n"*30), "")

    def test_selected_evidence_has_no_implicit_preference(self):
        from cpe.plant import encode
        table = dict(columns=["site", "days", "cost"], rows=[[9, 2, 4], [1, 1, 4], [3, 1, 5]])
        facts = scope.comparisons(table)
        self.assertIn("highest in the column", facts["9"])
        self.assertIn("several at the lowest", facts["1"])
        self.assertNotIn("highest", facts["1"])
        def writer(choice):
            return lambda *args: encode(dict(choice=choice, action="Act.", limitation="Caution.")).decode()
        self.assertEqual(scope.decide("brief", facts, writer("1")), facts["1"]+" Act. Caution.")
        with self.assertRaises(Halt):
            scope.decide("brief", facts, writer("2"))
        for bad in (dict(rows=[[1,2,3],[1,1,4]]), dict(rows=[[1,2,3],[2,1,True]]),
                    dict(columns=["site", "days", "DAYS"]), dict(columns=["site","days","<|x"])):
            self.assertFalse(scope.comparisons(dict(table, **bad)))
        constant = scope.comparisons(dict(table, rows=[[2,4,3],[4,4,7]]))
        self.assertIn("same for all rows", constant["2"])

    def test_count_decision_is_scoped_to_observed_profiles_and_not_the_sum(self):
        from cpe.plant import encode
        from unittest.mock import Mock
        order = dict(kind="investigation",request="compare",files={
            "t.csv":"team,u,v,n\nA,1,1,4\nA,1,0,3\nB,0,1,2\nB,1,0,6\nB,1,0,1\nC,1,1,9\n"})
        spec = tables.catalog(order)["t"]
        raw = encode(dict(group_by="team",count_name="n_events",total_name="spent",sum_fields="n",
                          test_fields="v,u",peers="",count_when="all_nonzero")).decode()
        prior = scope.aggregate(raw,"t",spec)
        def run(**edits):
            labels = dict(value1="0",value2="1",match="every",
                          primary="n_events high first",tie="spent low first",last="team low first")
            labels.update(edits)
            infer = Mock(return_value=encode(labels).decode())
            result = scope.classify("criterion", "t", spec, prior, infer)
            text = infer.call_args.args[2]["text"]
            self.assertIn("value1 for v, value2 for u", text)
            self.assertNotIn("all_nonzero", text)
            return result
        for edits in (dict(value2="unknown"),dict(row4="extra"),dict(value1=[]),
                      dict(match="unknown"),dict(tie="name; do something else")):
            self.assertEqual(run(**edits),prior)
        self.assertEqual(tables.run(order,"sql",run()[1])["rows"],
                         [["B",2,9],["A",1,7],["C",0,9]])
        self.assertEqual(tables.run(order,"sql",run(value2="0",match="any")[1])["rows"],
                         [["B",3,9],["A",1,7],["C",0,9]])
        self.assertEqual(tables.run(order,"sql",run(value2="0")[1])["rows"],
                         [["A",0,7],["B",0,9],["C",0,9]])
        self.assertTrue(run(tie="n_events low first")[1].endswith("ORDER BY 2 DESC"))
        self.assertNotIn("ORDER BY",run(primary="none")[1])
        with self.assertRaises(Halt):
            scope.aggregate(raw,"t",spec,membership={"row1":True})
        with self.assertRaises(Halt):
            scope.aggregate(raw,"t",spec,membership=dict(row1=1,row2=False,row3=False))
        with self.assertRaises(Halt):
            scope.classify("criterion","t",spec,prior,Mock(side_effect=Halt("stop")))

    def test_do_not_infer_a_population_without_variation_or_binary_contract(self):
        for rule,fields in (("maximum","u"),("always",""),("any_nonzero","u,v,w,x"),
                            ("all_zero","v"),("all_nonzero","u")):
            plan = dict(count_when=rule,test_fields=fields)
            spec = dict(columns=list("uvwx"), rows=[[0,1,1,1],[2,1,0,0]])
            self.assertEqual(scope.patterns(plan,spec),{})
