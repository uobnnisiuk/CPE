import json
import unittest

import test_e107 as lab
from test_modeling import ORDER, choose, nodes
from test_use import decide
from cpe.plant import Halt
from cpe.studio import use, runtime

FIRST = "The original exhibit is located at the back of the hall next to the display of early models."
TEXT = FIRST+" The hall is closed. The model remains on loan."
EDIT = json.dumps(dict(first="2",last="2",replacement="The hall is open."))


class Passages(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_selected(self):
        self.assertEqual(runtime.allocation("outcome"),runtime.allocation("retaintext"))
        d,r = self.produce("retaintext",[TEXT,choose("direct"),decide("replace"),EDIT,
                                       decide("ready")],ORDER)
        self.assertEqual(d["current"],TEXT.replace("closed","open")+"\n")
        self.assertEqual(len(nodes(d,"passages")),1)
        self.assertNotIn("closed",self.messages[-1])

    def test_group(self):
        self.assertEqual(use.apply(ORDER,TEXT,json.dumps(dict(first="2",last="3",replacement=""))),
                         FIRST+"\n")
        with self.assertRaises(Halt):
            use.apply(ORDER,TEXT,json.dumps(dict(first="3",last="1",replacement="gone")))

    def test_no_patch(self):
        d,r=self.produce("retaintext",[TEXT,choose("direct"),decide("ready")],ORDER)
        self.assertEqual((d["current"],r["calls"]),(TEXT+"\n",3))

    def test_no_change_on_unusable(self):
        d,r=self.produce("retaintext",[TEXT,choose("direct"),decide("replace"),"{}",
                                      lab.command("finish")],ORDER)
        self.assertEqual(d["current"],TEXT+"\n")
        self.assertFalse(nodes(d,"passages"))
