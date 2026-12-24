import unittest
from unittest.mock import patch

from cpe.plant import Halt, version
from cpe.studio import perturb, tables


class FieldContrast(unittest.TestCase):
    def setUp(self):
        self.order = dict(kind="investigation", request="Sum a column.", files={
            "a.csv": 'ID,bKey,name,x,y\n1,8,"a,b",3,20\n2,9,c,4,30\n'})

    def freeze(self, program="SELECT SUM(x) AS total FROM a", method="sql"):
        result = tables.run(self.order, method, program)
        self.assertEqual(result["status"], "sensitive")
        entry = tables.record(self.order, method, program, "sum", result)
        return self.order, entry, entry["ref"]

    def test_sql(self):
        args = self.freeze()
        before = version(list(args))
        probe = perturb.DEVICE.run(*args, "a.x")
        self.assertEqual((probe["parent"], probe["key"]), (args[2], "a.x"))
        self.assertEqual((probe["status"], probe["invocations"], probe["executions"]),
                         ("changed", 3, 6))
        self.assertEqual(probe["baseline"], version([["total"], [["7"]]]))
        self.assertEqual([item["digest"] for item in probe["controls"]],
                         [version([["total"], [[str(2*x)]]]) for x in perturb.VALUES])
        other = perturb.DEVICE.run(*args, "a.y")
        self.assertEqual(other["status"], "unchanged")
        self.assertEqual(version(list(args)), before)

    def test_python(self):
        args = self.freeze('def trial(data):\n    return [["n"], '
                           '[sum(r["x"] for r in data["a"])]]', "python")
        self.assertEqual(perturb.DEVICE.run(*args, "a.x")["status"], "changed")

    def test_reject_before_execution(self):
        order, entry, ref = self.freeze()
        self.assertEqual(perturb.options(order), ["a.x", "a.y"])
        with patch.object(tables, "run") as worker:
            for key in ("a.ID", "a.bKey", "a.name", "a.X", "x", "b.x", None):
                with self.assertRaises(Halt):
                    perturb.DEVICE.run(order, entry, ref, key)
            with self.assertRaises(Halt):
                perturb.DEVICE.run(dict(order, request="Changed"), entry, ref, "a.x")
            with self.assertRaises(Halt):
                perturb.DEVICE.run(order, entry, "stale", "a.x")
            worker.assert_not_called()

    def test_one_observed_change_is_enough_for_sensitivity(self):
        args = self.freeze("SELECT SUM(50/x) AS total FROM a")
        result = perturb.DEVICE.run(*args, "a.x")
        self.assertEqual([item["status"] for item in result["controls"]], ["unavailable", "changed"])
        self.assertEqual(result["status"], "changed")

    def test_valid_empty_filter(self):
        args = self.freeze("SELECT name FROM a WHERE x > 0 ORDER BY ID")
        result = perturb.DEVICE.run(*args, "a.x")
        self.assertEqual([item["status"] for item in result["controls"]], ["changed", "unchanged"])
        self.assertEqual(result["status"], "changed")

    def test_modified_input_still_subject_to_source_bounds(self):
        self.order["files"]["a.csv"] = "x,y\n"+("1,"+"a"*210+"\n")*150
        result = perturb.DEVICE.run(*self.freeze(), "a.x")
        self.assertEqual((result["status"], result["invocations"]), ("changed", 2))
        self.assertEqual(result["controls"][1]["status"], "unavailable")
        constant = perturb.DEVICE.run(*self.freeze("SELECT COUNT(*) AS total FROM a"), "a.x")
        self.assertEqual(constant["status"],"unavailable")

    def test_reproduction_failure(self):
        args = self.freeze()
        with patch.object(tables, "run", return_value=dict(status="invalid", reason="private")):
            result = perturb.DEVICE.run(*args, "a.x")
        self.assertEqual((result["status"], result["invocations"]), ("unavailable", 1))
        self.assertNotIn("private", str(result))

    def test_retract_only_affected_measurement(self):
        from types import SimpleNamespace
        from cpe.studio.desk import Desk
        ws = Desk()
        for name in ("x","y"):
            order,entry,ref = self.freeze("SELECT SUM("+name+") AS total FROM a")
            ws.observations[name]=entry
        cell = SimpleNamespace(tool=lambda role,need,*args:perturb.DEVICE.run(*args))
        dispatch = lambda op,role,call,ctx:call()
        proposal = dict(field="a.x")
        self.assertFalse(perturb.check(cell,ws,order,"y",proposal,dispatch))
        self.assertTrue(perturb.check(cell,ws,order,"x",proposal,dispatch))
        self.assertEqual(set(ws.available()),{"x"})
        self.assertEqual(ws.withdrawn["y"]["parent"],ws.observations["y"]["ref"])
        self.assertEqual(set(ws.observations),{"x","y"})

    def test_no_authority_in_prediction(self):
        for text in ("{}",'{"field":"a.x","rule":"R","ship":true}',
                     '{"field":"filename","rule":"R"}','{"field":"none","rule":"n"}'):
            self.assertIsNone(perturb.hypothesis("brief", self.order, lambda *_:text))
        valid=perturb.hypothesis("brief",self.order,lambda *_:'{"field":"a.x","rule":"R"}')
        self.assertEqual(valid,dict(field="a.x",rule="R"))
