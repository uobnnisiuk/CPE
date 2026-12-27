import unittest

import test_e107 as lab
from test_modeling import ORDER, choose
from test_passages154 import TEXT
from test_use import decide
from cpe.studio import runtime


class AudienceFirst(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_instruction_changes_only_first_generation(self):
        self.assertEqual(runtime.allocation("outcome"), runtime.allocation("audiencefirst"))
        for continuation in ([decide("ready")], [decide("replace"), lab.ANSWER, decide("ready")]):
            replies = [TEXT, choose("direct"), *continuation]
            before, _ = self.produce("outcome", list(replies), ORDER)
            old = self.messages
            after, _ = self.produce("audiencefirst", list(replies), ORDER)
            self.assertIn("justify the conclusion", old[0])
            self.assertIn("Keep source wording", self.messages[0])
            self.assertEqual(old[1:], self.messages[1:])
            self.assertEqual(before["current"], after["current"])
