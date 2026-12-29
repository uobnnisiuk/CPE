import unittest
from unittest.mock import patch

import test_e107 as lab
import test_shape207 as shape
from cpe.studio import runtime
from test_construct import events
from test_bridge207 import ORDER, BASE


class Use(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_ordinary_prefix_and_new_consumer(self):
        control,u = self.produce("baseunita",[BASE]*5,ORDER)
        before = self.messages
        product,b = self.produce("basebridgea",[BASE]*5,ORDER)
        self.assertEqual(before,self.messages)
        self.assertEqual(control["attempts"],product["attempts"][:5])
        self.assertEqual((b["status"],b["calls"],b["tools"]-u["tools"]),("Review",5,1))
        plan, = events(product,"salvage")
        self.assertEqual(plan["edit"]["kind"],"filter")
        self.assertEqual(product["attempts"][-1]["units"]["totals"],
                         product["attempts"][plan["inputs"][0]-1]["units"]["totals"])

    def test_shape(self):
        product,b = self.produce("basebridgeb",[shape.PROVIDER+shape.BODY]*5,shape.ORDER)
        self.assertEqual((b["status"],b["calls"]),("Review",5))
        plan, = events(product,"salvage")
        self.assertEqual(plan["edit"]["kind"],"shape")

    def test_ambiguous_and_easy(self):
        with patch("cpe.studio.projection.match",return_value=dict(ties=2)) as match:
            d,r = self.produce("basebridgeb",[lab.GOOD])
            match.assert_not_called()
            self.assertEqual((r["status"],r["calls"]),("Review",1))
            d,r = self.produce("basebridgeb",[BASE]*5,ORDER)
            match.assert_called()
            self.assertFalse(events(d,"salvage"))
        self.assertEqual(runtime.allocation("basebridgeb"),runtime.allocation("baseunitb"))
