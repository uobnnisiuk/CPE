import json
import unittest

import test_e107 as lab
from cpe.studio import runtime, use
from test_modeling import ORDER, NEW, choose, nodes


def decide(text):
    return json.dumps(dict(requirement=text))


class DirectUse(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_whole_source_and_stop(self):
        order = dict(ORDER, files={"item.md":lab.ANSWER})
        d,r = self.produce("deliveronly",["@item.md",choose("direct"),decide("READY")],order)
        self.assertEqual(runtime.allocation("deliveronly"),runtime.allocation("audiencefirst"))
        self.assertEqual(d["current"],lab.ANSWER+"\n")
        self.assertEqual((r["calls"],d["stop"],r["status"]),(3,"proposed complete","Review"))
        self.assertFalse(nodes(d,"replacement"))

    def test_no_reference_following_or_unrequested_read(self):
        for raw in ("@../other.md","@b.md more","@b.md\nother"):
            self.assertEqual(use.initial_text(raw,ORDER),raw+"\n")

    def test_actual_clause_allows_change(self):
        d,_ = self.produce("deliveronly",[lab.ANSWER,choose("direct"),
            decide(ORDER["request"]),NEW,decide("READY")],ORDER)
        self.assertEqual(d["current"],NEW+"\n")
        self.assertEqual(len(nodes(d,"replacement")),1)

    def test_unsupported_quote_never_orders_replacement(self):
        d,_ = self.produce("deliveronly",[lab.ANSWER,choose("direct"),
             decide("Missing a table."),lab.command("finish")],ORDER)
        self.assertEqual(nodes(d,"use")[0]["judgement"]["action"],"investigate")
        self.assertFalse(nodes(d,"replacement"))
