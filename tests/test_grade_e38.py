"""Synthetic sealed jobs. No models, real orders or grading labels are needed."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import grade_e38 as grader
from cpe.generative import dispatch, runtime
from cpe.generative.llama import Local
from cpe.plant import Plant, decode, digest, encode, read, version


class Fixture:
    profile = Local("q40").profile

    def __init__(self, threshold):
        self.threshold = threshold

    def count(self, message, timeout):
        return 100

    def generate(self, message, limit, seed, timeout):
        code = ("    return {'total': min(sum(xs), " + str(self.threshold)
                + "), 'size': len(xs), 'low': min(xs, default=0)}")
        return dict(text=code, seed=seed, input=100, output=40, prompt=version(Local().prompt(message)))


class IndependentGradeTests(TestCase):
    def setUp(self):
        base = Path(self.enterContext(TemporaryDirectory()))
        self.root, self.private, self.public = base/"runs", base/"held", base/"public"
        self.root.mkdir()
        self.private.mkdir()
        (self.public/"checks").mkdir(parents=True)
        self.enterContext(patch.object(grader, "PUBLIC", self.public))
        self.cases = []

    def add(self, key, threshold=999):
        room = self.root/key
        plant = Plant(room)
        tests = [dict(args=[[i]], expected=dict(total=i, size=1, low=i)) for i in range(49)]
        api = dict(name="measure", args=["xs"], spec="Measure the list.", tests=tests[:5],
                   fields=dict(total="Sum", size="Length", low="Minimum, 0 for empty"))
        order = dict(request="Summarize the input.", interface=api)
        approval = dict(contract="examples/1", attachment=version(order), policy=tests[5:17])
        filename = key+".json"
        for src, copy, data in ((self.public, "input.json", order),
                                (self.public/"checks", "assurance.json", approval)):
            (src/filename).write_bytes(encode(data))
            (room/copy).write_bytes(encode(data))
        (self.private/filename).write_bytes(encode(tests[17:]))
        self.cases.append(dict(key=key, sha256=version(order), assurance=version(approval),
                               grading=version(tests[17:])))
        (self.public/"manifest.json").write_bytes(encode(dict(orders=self.cases)))
        routing = room/"route.json"
        plan = dispatch.decide(encode(order), version(approval), "fixed")
        routing.write_bytes(encode(plan))
        runtime.submit(plant, "job", order["request"], room/"input.json", Fixture(threshold),
                       expected_attachment=version(order), route="single",
                       routing=routing, expected_routing=version(plan),
                       assurance=room/"assurance.json", expected_assurance=version(approval))
        meter = dict(manifest=digest(read(room/"runs/job/manifest.json")), elapsed_ns=10**10, route="whole")
        (self.root/filename).write_bytes(encode(meter))

    def test_grades_the_package_and_keeps_qa_denial(self):
        self.add("pass")
        self.add("escape", 16)
        self.add("deny", 4)
        self.add("fail", 0)
        results = grader.grade(self.root, self.private)
        self.assertEqual(set(results), {"pass", "escape", "deny", "fail"})
        self.assertTrue(results["pass"]["accepted"])
        self.assertEqual(results["pass"]["private_n"], 32)
        self.assertEqual((results["escape"]["private"], results["escape"]["qa"]), ("Fail", "Pass"))
        self.assertTrue(results["escape"]["escape"])
        for key, status in (("deny", "Blocked"), ("fail", "Exhausted")):
            row = results[key]
            self.assertEqual(row["status"], status)
            self.assertFalse(row["accepted"] or row["delivered"] or row["escape"])
            self.assertIsNone(row["product"])
            self.assertEqual(row["private"], "NotRun")
        self.assertNotIn("expected", str(results))

    def test_drift_in_meter_route_archive_or_cases(self):
        self.add("task")
        room, meter = self.root/"task", self.root/"task.json"
        fields = decode(read(meter))
        for path, data in ((meter, encode(dict(fields, elapsed_ns=True))),
                           (meter, encode(dict(fields, manifest="1"*64))),
                           (meter, encode(dict(fields, route="menu"))),
                           (room/"route.json", b"{}"), (room/"assurance.json", b"{}"),
                           (room/"runs/job/delivery.zip", b"missing"),
                           (self.private/"task.json", b"[]")):
            old = read(path)
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                grader.grade(self.root, self.private)
            path.write_bytes(old)
        rows = decode(read(self.private/"task.json"))
        rows[-1] = decode(read(room/"assurance.json"))["policy"][0]
        (self.private/"task.json").write_bytes(encode(rows))
        self.cases[0].update(grading=version(rows))
        (self.public/"manifest.json").write_bytes(encode(dict(orders=self.cases)))
        with self.assertRaises(ValueError):
            grader.grade(self.root, self.private)
