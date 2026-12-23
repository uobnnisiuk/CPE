"""Synthetic, local-only grading fixtures. Real sealed graphs, no model or held study data."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import grade_e32 as qa
from cpe.folio import control
from cpe.folio.allocation import decide
from cpe.generative.llama import Local
from cpe.plant import digest, encode, version


ORDER = dict(request="Quote the meeting time and location.", title="Meeting",
             sections=[dict(heading="Time", question="When?"), dict(heading="Place", question="Where?")],
             sources=[dict(id=f"s{i}", origin="Notice", text=t)
                      for i, t in enumerate(("Noon in Hall A.", "At noon.", "Reception follows."), 1)])
ALLOWED = [["s1", "s2"], ["s1"]]


class Reader:
    profile = control.PROFILE

    def __init__(self, proposal):
        self.proposal = proposal

    def count(self, message, timeout):
        return 100

    def generate(self, message, limit, seed, timeout):
        return dict(text=encode(self.proposal).decode(), input=100, output=16, seed=seed,
                    prompt=version(Local().prompt(message)))


class FreshGradeTests(TestCase):
    def setUp(self):
        base = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(qa, "ROOT", base))
        self.held = base/"synthetic.json"
        self.root = base/"batch"
        self.cases = []

    def add(self, key, q1="s1", alternative="none", votes=None):
        folder = self.root/key
        folder.mkdir(parents=True)
        source = encode(ORDER)
        self.cases.append(dict(key=key, sha256=digest(source)))
        reader = Reader(dict(q1=q1, q2="s1", alt_q1=alternative, alt_q2="none"))
        view = control.prepare(folder, source, reader, principal="desk", mode="contrast", ticket=key)
        flags = qa.attest(ORDER, view["offers"], ALLOWED) if votes is None else votes
        receipt = decide(view, "examiner", flags)
        approval = version(receipt)
        result = control.finish(folder, source, view["seal"], receipt, approval)
        manifest = digest((folder/"runs/job/manifest.json").read_bytes())
        meter = dict(checkpoint=view["seal"], approval=approval, manifest=manifest, status=result["status"])
        (self.root/(key+".json")).write_bytes(encode(meter))
        raw = encode({c["key"]: ALLOWED for c in self.cases})
        self.held.write_bytes(raw)
        for era in (35, 36):
            public = qa.ROOT/f"examples/e{era}"
            public.mkdir(exist_ok=True, parents=True)
            (public/(key+".json")).write_bytes(source)
            (public/"manifest.json").write_bytes(encode(dict(orders=self.cases, review=digest(raw))))

    def test_nonexclusive_hits_are_not_accepted_or_disclosed(self):
        self.add("joined", alternative="s2")
        self.add("blocked")
        self.add("wrong", q1="s3")
        for era in (35, 36):
            report = qa.grade(era, self.root, self.held)
            self.assertEqual(report["totals"], dict(orders=3, delivered=1, accepted=1, failed=2,
                             statuses=dict(Delivered=1, Blocked=2), escapes=0, questions=6,
                             primary_hits=5, offer_hits=5, duplicates=2, delivered_hits=2))
            self.assertEqual(report["orders"]["blocked"]["delivered_hits"], 0)
            self.assertTrue(report["orders"]["joined"]["accepted"])
            for item in report["orders"].values():
                self.assertEqual(set(item), {"accepted", "status", "delivery", "escape", "manifest",
                                             "questions", "primary_hits", "offer_hits", "duplicates",
                                             "delivered_hits"})

    def test_sealed_but_unpermitted_approval_and_false_block(self):
        self.add("wrong", q1="s3", votes=[[True], [True]])
        with self.assertRaises(ValueError):
            qa.grade(35, self.root, self.held)

    def test_block_despite_feasible_authorized_assignment(self):
        self.add("blocked", alternative="s2", votes=[[True, False], [True]])
        with self.assertRaises(ValueError):
            qa.grade(36, self.root, self.held)

    def test_changed_meter_original_or_resealed_records(self):
        self.add("joined", alternative="s2")
        folder = self.root/"joined"
        meter = self.root/"joined.json"
        original = qa.parse(meter.read_bytes())
        for key in ("manifest", "checkpoint", "approval"):
            meter.write_bytes(encode(dict(original, **{key: "0"*64})))
            with self.assertRaises(ValueError):
                qa.grade(35, self.root, self.held)
        meter.write_bytes(encode(original))
        (folder/"input.json").write_bytes(encode(ORDER)+b" ")
        with self.assertRaises(ValueError):
            qa.grade(35, self.root, self.held)
        (folder/"input.json").write_bytes(encode(ORDER))
        for phase, name, patch_data, key in (
                ("prepare", "g3.json", dict(offers=[["s3"], ["s1"]]), "checkpoint"),
                ("job", "review.json", dict(chosen=["s3", "s1"]), "manifest"),
                ("job", "evidence.json", dict(properties={}), "manifest")):
            path = folder/"runs"/phase
            seal, files = qa.sealed(path)
            old = (path/"manifest.json").read_bytes()
            self.assertEqual(original[key], seal)
            changed = encode(dict(qa.parse(files[name]), **patch_data))
            (path/name).write_bytes(changed)
            altered = encode(dict(qa.parse(old), **{name: digest(changed)}))
            (path/"manifest.json").write_bytes(altered)
            meter.write_bytes(encode(dict(original, **{key: digest(altered)})))
            with self.assertRaises(ValueError):
                qa.grade(35, self.root, self.held)
            (path/name).write_bytes(files[name])
            (path/"manifest.json").write_bytes(old)
