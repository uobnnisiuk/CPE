"""Injected responses check authority and scope only. They are not production evidence."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cpe.generative import plugins, runtime, software, workflow
from cpe.generative.llama import Local
from cpe.plant import Halt, Plant, audit, decode, read
from test_graph_e6 import Inject


ORDER = Path(__file__).resolve().parents[1]/"examples/e6/pilot.json"
BODY = """    count = 0
    for x in values:  // count negative values
        if x < 0:
            count += 1
    return dict(size=len(values), total=sum(values), negative=count)"""


class Intake(unittest.TestCase):
    def test_restricted_rewrite(self):
        self.assertEqual(software.line_comments(BODY), (BODY.replace("//", "#"), "suite-comment"))
        for line in ('    return value // 2', '    if x // 2:  // half',
                     '    if x:  // 2', '    if "x:  // prose":  // text', '    if x:  // ok; f()',
                     '    if x:  // note\r', '    if x:  // note # done',
                     '    if x:  // invalid\\', '    text = """\n'+BODY+'\n"""',
                     '    return "if x:  // text"', '    if x:  // text\n    # next'):
            self.assertEqual(software.line_comments(line), (line, "none"))

    def test_cannot_edit_parent_or_other_format(self):
        for prefix, policy, constraint in (("parent", "bound-v2", "plain-v1"),
                                           ("", "prefix-v1", "plain-v1"),
                                           ("", "bound-v2", "unknown")):
            with self.assertRaises(Halt):
                workflow.candidate_text({"constraint": constraint}, BODY, prefix,
                                        policy, None, harness="clean")

    def test_approval_still_requires_real_inspection(self):
        with TemporaryDirectory() as tmp:
            plant = Plant(Path(tmp)/"work")
            for name, code, mode, allowed in (
                    ("control", BODY, "plain", False),
                    ("fixed", BODY, "clean", True),
                    ("logic", BODY.replace("x < 0", "x > 0"), "clean", False),
                    ("denied", "    import sys\n"+BODY, "clean", False)):
                model = Inject([code]*3)
                model.profile = Local("q40").profile
                summary = runtime.submit(plant, name, decode(read(ORDER))["request"], ORDER,
                                         model, selection=plugins.Selection(harness=mode))
                path = plant.lookup(name)
                self.assertEqual(summary["status"] == "Delivered", allowed)
                events = map(decode, read(path/"events.jsonl").splitlines())
                edits = [e["details"]["edit"] for e in events if e["event"] == "Generated"]
                self.assertTrue(edits)
                self.assertEqual(set(edits), {"none" if mode == "plain" else "suite-comment"})
                for item in ("delivery.zip", "permit.json"):
                    self.assertEqual(item in audit(path), allowed)
