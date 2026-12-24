"""Synthetic attachments and isolated measurement workers. No model calls."""
from unittest import TestCase
from unittest.mock import patch

from cpe.plant import Halt, version
from cpe.resources import Bank
from cpe.studio import tables


ORDER = dict(kind="investigation", request="Calculate net cost.", files={
    "sales.csv": "sku,units\n01,4\n02,-1\n",
    "prices.csv": 'sku,cost,label\n01,5,"red, small"\n02,3,blue\n',
    "note.md": "# Returns\nNegative units denote returns.",
})
SQL = "SELECT sum(units * cost) AS net FROM sales JOIN prices USING (sku)"
PYTHON = """def trial(data):
    prices = {r['sku']: r['cost'] for r in data['prices']}
    total = sum(r['units'] * prices.get(r['sku'], 0) for r in data['sales'])
    return [['net'], [total]]
"""


class Attachments(TestCase):
    def test_schema_and_quoted_fields(self):
        data = tables.catalog(ORDER)
        self.assertEqual(data["sales"], dict(columns=["sku", "units"], types=["text", "int"],
                                             rows=[["01", 4], ["02", -1]]))
        self.assertEqual(data["prices"]["rows"][0], ["01", 5, "red, small"])
        self.assertEqual(data["sources"]["rows"], [["note.md", "Returns", ORDER["files"]["note.md"]]])

    def test_bad_scope_sources_and_bounds(self):
        for change in (dict(kind="other"), dict(permit=True), dict(request="x"*2401), dict(files={}),
                       dict(files={f"n{i}.md": "ok" for i in range(9)}), dict(files={"a.md": "x"*32001})):
            with self.subTest(keys=list(change)), self.assertRaises(Halt):
                tables.catalog(dict(ORDER, **change))
        for name in ("../data.csv", "sources.csv", "sqlite_master.csv", "data.py"):
            with self.subTest(name=name), self.assertRaises(Halt):
                tables.catalog(dict(ORDER, files={name: "x\n1"}))
        for raw in ("x", "a,A\n1,2", "a,b\n1", 'x\n"oops', "x\n<|", "x\n\x00", "x\n"+"1\n"*1501,
                    "x\n"+"a"*241, "a,b,c,d,e,f,g,h,i,j,k,l,m\n"+"1,"*12+"1"):
            with self.subTest(raw=raw[:20]), self.assertRaises(Halt):
                tables.catalog(dict(ORDER, files={"data.csv": raw}))

    def test_selection_and_refusal_before_dispatch(self):
        bank = Bank(list(tables.DEVICES.values()))
        for device in tables.DEVICES.values():
            self.assertEqual(bank.eligible(device.spec, "L1", 1), (device.identity,))
            for actor in ("L2", "L3", "QA", "GOV", "Release"):
                self.assertFalse(bank.eligible(device.spec, actor, 1))
            self.assertFalse(bank.eligible(device.spec, "L1", 0))
        with patch.object(tables.subprocess, "run") as worker:
            for op, code in (("shell", "ls"), ("write", SQL), ("sql", ""), ("python", "x"*3201),
                             ("sql", "<|"), ("python", "\x00")):
                with self.subTest(op=op), self.assertRaises(Halt):
                    tables.run(ORDER, op, code)
            worker.assert_not_called()
            worker.side_effect = OSError
            self.assertEqual(tables.run(ORDER, "sql", SQL)["status"], "unavailable")


class Measurements(TestCase):
    def test_join_and_removals(self):
        for op, code in (("sql", SQL), ("python", PYTHON)):
            with self.subTest(op=op):
                result = tables.DEVICES[op].run(ORDER, code)
                self.assertEqual(result["status"], "sensitive", result)
                self.assertEqual((result["columns"], result["rows"]), (["net"], [[17]]))
                changes = {"sales": True, "prices": True}
                if op == "python":
                    changes["sources"] = False
                else:
                    self.assertIn(["prices", "cost"], result["read"])
                self.assertEqual(result["changed_on_removal"], changes)
                self.assertEqual(result["executions"], 1 + len(changes))

    def test_access_alone_and_partial_dependence(self):
        for op, code in (("sql", "SELECT 17 FROM sales LIMIT 0"),
                         ("sql", "SELECT 17"), ("sql", "SELECT 17 + 0 * count(*) FROM sales"),
                         ("sql", "SELECT NULL FROM sales"),
                         ("python", "def trial(data): return [['net'], [17]]"),
                         ("python", "def trial(data): return [['net'], [data['sales'][0]['units']]]")):
            with self.subTest(code=code):
                self.assertEqual(tables.run(ORDER, op, code)["status"], "inconclusive")
        query = "SELECT sum(units) + 0 * (SELECT count(*) FROM prices) FROM sales"
        result = tables.run(ORDER, "sql", query)
        self.assertEqual(result["changed_on_removal"], {"sales": True, "prices": False})
        self.assertEqual(result["status"], "inconclusive")

    def test_removal_can_detect_presence_without_verifying_the_value(self):
        query = "SELECT 99 AS net FROM sales LIMIT 1"
        result = tables.run(ORDER, "sql", query)
        self.assertEqual(result["status"], "sensitive")
        entry = tables.record(ORDER, "sql", query, "net cost", result)
        self.assertEqual(entry["data"]["scope"], "row multiset changed under removal only")
        self.assertNotIn("verdict", result)

    def test_removal_compares_bags(self):
        code = "def trial(data): return [['x']] + ([[1], [2]] if data['sales'] else [[2], [1]])"
        self.assertEqual(tables.run(ORDER, "python", code)["status"], "inconclusive")
        duplicate = code.replace("[[1], [2]]", "[[2], [1], [1]]")
        self.assertEqual(tables.run(ORDER, "python", duplicate)["status"], "sensitive")

    def test_sql_restrictions(self):
        for query in ("DELETE FROM sales", "WITH t AS (SELECT 1) DELETE FROM sales",
                      "SELECT 1; SELECT 2", "SELECT * FROM sqlite_master", "SELECT random()",
                      "SELECT * FROM sales a, sales b, sales c, sales d, sales e",
                      "SELECT 1,2,3,4,5,6,7,8,9,10,11"):
            with self.subTest(query=query):
                self.assertEqual(tables.run(ORDER, "sql", query)["status"], "invalid")

    def test_python_restrictions(self):
        for body in ("import os", "return open('x')", "return data.__class__",
                     "data['sales'].clear(); return [['x'], [1]]", "return [['x'], [1, 2]]",
                     "return [['x']] + [[1]]*17", "return [['x'], ['a'*241]]"):
            with self.subTest(body=body):
                self.assertEqual(tables.run(ORDER, "python", "def trial(data): "+body)["status"], "invalid")

    def test_reuse_binds_program_result_and_entire_order(self):
        result = tables.run(ORDER, "sql", SQL)
        entry = tables.record(ORDER, "sql", SQL, "net cost", result)
        ref = entry["ref"]
        self.assertEqual(tables.retrieve(ORDER, entry, ref), result)
        self.assertEqual(entry["data"]["sources"], {k: version(v) for k, v in ORDER["files"].items()})
        changed = dict(ORDER, files={**ORDER["files"], "note.md": "Edited unused note"})
        for order, key in ((changed, ref), (dict(ORDER, request="Changed"), ref), (ORDER, "old")):
            with self.assertRaises(Halt):
                tables.retrieve(order, entry, key)
        for status in ("inconclusive", "invalid", "unavailable"):
            other = tables.record(ORDER, "sql", SQL, "net cost", dict(result, status=status))
            with self.assertRaises(Halt):
                tables.retrieve(ORDER, other, other["ref"])
        for change in (dict(program="SELECT 17"), dict(result=dict(result, rows=[[18]]))):
            altered = dict(entry, data=dict(entry["data"], **change))
            with self.assertRaises(Halt):
                tables.retrieve(ORDER, altered, ref)
