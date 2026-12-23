"""Small synthetic fixtures only. No access to the private evaluation cohorts."""
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import grade_e32 as qa


def binary(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2)+"\n").encode()


ORDER = dict(request="Quote one record.", title="Test",
             sections=[dict(heading="Site", question="Where?")],
             sources=[dict(id=f"s{i}", origin="Record", text=x)
                      for i, x in enumerate(("Here", "There", "Nearby", "North"), 1)])


def package(choice):
    data = BytesIO()
    ref = dict(**ORDER["sections"][0], **ORDER["sources"][choice-1])
    with ZipFile(data, "w") as z:
        z.writestr("evidence.json", binary([ref]))
        z.writestr("brief.txt", f'Test\n\n【Site】\nWhere?\n「{ref["text"]}」\n出典　Record [s{choice}]\n')
    return data.getvalue()


def seal(folder, content):
    for name, raw in content.items():
        (folder/name).write_bytes(raw)
    (folder/"manifest.json").write_bytes(binary({k: qa.digest(v) for k, v in content.items()}))


class ReviewerTests(unittest.TestCase):
    def test_proposals_and_alternatives(self):
        allowed = [["s2", "s4"]]
        offers = [["s4", "s3", "s2"]]
        self.assertEqual(qa.attest(ORDER, offers, allowed), [[True, False, True]])
        self.assertEqual(qa.attest(ORDER, [["s1"]], allowed), [[False]])
        for malformed in ([], ["s1"], [["s1"], ["s2"]], [["s2", "s2"]], [[]],
                          [["s5"]], [[True]], [[{}]], [["s1", "s2", "s3", "s4"]]):
            with self.subTest(malformed=malformed), self.assertRaises(ValueError):
                qa.attest(ORDER, malformed, allowed)
        with self.assertRaises(ValueError):
            qa.attest(ORDER, offers, [[]])
        bad = deepcopy(ORDER)
        bad["sources"][-1]["id"] = "s1"
        with self.assertRaises(ValueError):
            qa.attest(bad, offers, allowed)


class GradeTests(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in ("grade_e32.py", "grade_papers.py"):
            copyfile(qa.ROOT/name, base/name)
        self.enterContext(patch.object(qa, "ROOT", base))
        self.public = base/"examples/e32"
        self.public.mkdir(parents=True)
        self.held = base/"review.json"
        self.folder = base/"experiment"
        data = binary(ORDER)
        binding = qa.digest(data)
        self.jobs, rows = {}, []
        for key, choice in (("right", 2), ("wrong", 1), ("broken", -1), ("none", 0)):
            (self.public/(key+".json")).write_bytes(data)
            rows.append(dict(key=key, sha256=binding))
            job = self.folder/key/"runs/job"
            job.mkdir(parents=True)
            files = {"g1.json": binary(dict(inputs=dict(order=binding))), "g2.json": b"{}",
                     "events.jsonl": b"{}\n", "instance.json": b"{}", "decision.json": b"{}",
                     "summary.json": binary(dict(status="Delivered" if choice else "Blocked",
                                                 attachment=binding))}
            if choice:
                blob = package(choice) if choice > 0 else b"not a zip"
                files["candidate.zip"] = files["delivery.zip"] = blob
                files["g3.json"] = b"{}"
                sha = qa.digest(blob)
                files["evidence.json"] = binary(dict(package=sha, g1=qa.digest(files["g1.json"]),
                                                     g3=qa.digest(files["g3.json"])))
                files["gate.json"] = binary(dict(package=sha, evidence=qa.digest(files["evidence.json"])))
                files["permit.json"] = binary(dict(package=sha, gate=qa.digest(files["gate.json"])))
            self.jobs[key] = (job, files)
            seal(job, files)
        self.held.write_bytes(binary({k: [["s2", "s4"]] for k in self.jobs}))
        (self.public/"manifest.json").write_bytes(binary(dict(orders=rows, review=qa.digest(self.held.read_bytes()))))

    def test_isolated_grading_counts_every_order(self):
        result = qa.grade(32, self.folder, self.held)
        self.assertEqual(result["totals"], dict(orders=4, delivered=3, accepted=1, failed=3, escapes=2,
                                                statuses=dict(Blocked=1, Delivered=3)))
        self.assertTrue(result["orders"]["right"]["accepted"])
        self.assertFalse(result["orders"]["none"]["escape"])
        self.assertFalse(any("supported" in r for r in result["orders"].values()))
        output = qa.ROOT/"grade.json"
        cmd = [sys.executable, "-I", "-B", qa.ROOT/"grade_e32.py", "32", self.folder, self.held, output]
        subprocess.run(cmd, check=True, capture_output=True)
        self.assertEqual(qa.parse(output.read_bytes()), result)
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)

    def test_missing_or_swapped_evidence_cannot_be_resealed(self):
        job, files = self.jobs["right"]
        for victim in ("evidence.json", "permit.json", "gate.json", "g2.json"):
            seal(job, {k: v for k, v in files.items() if k != victim})
            (job/victim).unlink()
            with self.assertRaises(ValueError):
                qa.grade(32, self.folder, self.held)
        seal(job, dict(files, **{"delivery.zip": package(4)}))
        with self.assertRaises(ValueError):
            qa.grade(32, self.folder, self.held)

    def test_version_binding_and_complete_cohort(self):
        self.held.write_bytes(self.held.read_bytes()+b" ")
        with self.assertRaises(ValueError):
            qa.grade(32, self.folder, self.held)
        self.held.write_bytes(self.held.read_bytes()[:-1])
        (self.folder/"none").rename(qa.ROOT/"removed")
        with self.assertRaises(ValueError):
            qa.grade(32, self.folder, self.held)

    def test_preparation_cannot_ship(self):
        prep = self.folder/"none/runs/prepare"
        prep.mkdir()
        self.assertEqual(qa.grade(32, self.folder, self.held)["totals"]["accepted"], 1)
        (prep/"delivery.zip").write_bytes(package(2))
        with self.assertRaises(ValueError):
            qa.grade(32, self.folder, self.held)
