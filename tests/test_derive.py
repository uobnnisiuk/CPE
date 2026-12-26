import json
import unittest

import test_e107 as lab
from test_construct import events

ORDER = dict(kind="argument",request="Explain the possible count of things.",files={"notes.md":"The count is three."})
OLD = "The answer is 2 things in total because the supplied count explicitly describes this number of things."
NEW = OLD.replace("2", "3")
MODEL = "(declare-const x Int) (assert (= x 3))"
BUILD = json.dumps(dict(action="build",design="give the required count"))


class Translate(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_rebuild(self):
        data, stats = self.produce("derive",[OLD,MODEL,'{"x":"2"}',BUILD,NEW,'{"x":"3"}'],ORDER)
        self.assertEqual(stats["status"],"Review")
        mapping = {n["number"]:n["result"]["status"] for n in events(data,"application")}
        self.assertEqual(mapping,{1:"unsat",2:"sat"})
        self.assertTrue(events(data,"installation")[0]["changed"])
        self.assertNotIn(OLD,self.messages[1])
        self.assertNotIn(OLD,self.messages[4])
        self.assertIn('"x":3', self.messages[4])

    def test_no_spurious_binding_and_recovery(self):
        keep = json.dumps(dict(action="keep",design="preserve"))
        data,_ = self.produce("derive",[NEW,"incorrect",MODEL,'{"x":"2"}',keep],ORDER)
        self.assertEqual(events(data,"application")[0]["result"]["status"],"unmapped")
        self.assertEqual(len(events(data,"formulation")),2)
        self.assertFalse(events(data,"installation"))

    def test_device_also_available_in_control(self):
        data,_ = self.produce("toolroom",[NEW,lab.command("smt"),MODEL,lab.command("finish")],ORDER)
        self.assertTrue(events(data,"formulation")[0]["result"]["unique"])

    def test_skip(self):
        data,_ = self.produce("derive",[NEW,"DIRECT",'{"effect":"Everything present","action":"ready"}'],ORDER)
        self.assertFalse(events(data,"application"))
