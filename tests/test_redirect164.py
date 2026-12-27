import unittest

import test_e107 as lab
from test_modeling import ORDER, choose, nodes
from test_use import decide
from test_passages154 import TEXT, EDIT
from cpe.studio import runtime


class Redirect(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_same_input_before_consumption(self):
        self.assertEqual(runtime.allocation("outcome"),runtime.allocation("redirectuse"))
        replies = [TEXT,choose("direct"),decide("ready")]
        self.produce("outcome",replies,ORDER)
        old = self.messages
        d,r = self.produce("redirectuse",replies,ORDER)
        self.assertEqual(old[:2],self.messages[:2])
        self.assertEqual((r["calls"],d["current"]),(3,TEXT+"\n"))

    def test_reconsider_scope_after_use(self):
        d,r = self.produce("redirectuse",[TEXT,choose("direct"),decide("patch"),EDIT,
            decide("replace"),lab.ANSWER,decide("ready")],ORDER)
        self.assertEqual((len(nodes(d,"passages")),len(nodes(d,"replacement"))),(1,1))
        self.assertIn("open",self.messages[4])
        self.assertNotIn(TEXT,self.messages[5])
        self.assertEqual(d["current"],lab.ANSWER+"\n")

    def test_uncertain_can_change_method(self):
        d,r = self.produce("redirectuse",[TEXT,choose("direct"),decide("investigate"),
                                       lab.command("finish")],ORDER)
        self.assertEqual(d["stop"],"agent")
        self.assertEqual(len(d["attempts"]),1)

    def test_invalid_scope_keeps_actual(self):
        d,r = self.produce("redirectuse",[TEXT,choose("direct"),decide("patch"),"{}",
                                       lab.command("finish")],ORDER)
        self.assertEqual(d["current"],TEXT+"\n")
        self.assertFalse(nodes(d,"passages"))
