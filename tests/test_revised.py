"""Synthetic prior observations, conditional allocation and paired publications."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cpe import assess, methods
from cpe.evidence import documents, inspector, planning, runtime
from cpe.plant import Halt, Plant, audit, decode, encode, read, version
from test_paper_safety import Reader

TAG = "origin/2/通達"


def history():
    for run in range(3):
        for slot, tag in enumerate((TAG, "origin/2/草稿")):
            yield (run, slot, dict(coverage=5, margin=0), slot == 0, True), [tag, tag]


def policy(rows):
    evidence = methods.strata(rows, planning.FEATURES)
    return methods.combine(planning.SCOPE, planning.FEATURES, evidence, ["a"*64])


class RevisedMethodsTests(unittest.TestCase):
    def test_router_code_revision_is_pinned(self):
        with TemporaryDirectory() as folder:
            src = Path(folder)/"attachment"
            src.write_bytes(b"{}")
            pins = runtime.Inputs(src)
            real = read
            router = pins.paths["methods.py"]
            with patch("cpe.plant.read", side_effect=lambda path: b"changed" if path == router else real(path)):
                with self.assertRaisesRegex(Halt, "stale methods"):
                    pins.check()

    def test_repeated_tags_are_not_extra_evidence(self):
        rows = list(history())
        rules = policy(rows)
        self.assertEqual(set(rules["rules"]), {TAG})
        self.assertEqual(rules["rules"][TAG]["count"], 3)
        self.assertFalse(policy(rows[:-2])["rules"])
        with self.assertRaises(Halt):
            policy([(rows[0][0], ["*"])] + rows[1:])

    def test_assignment_requires_both_tag_and_threshold(self):
        rules = policy(history())
        features = [dict(coverage=n, margin=0) for n in (5, 4, 99)]
        tags = [[TAG], [TAG], []]

        def use(p):
            return methods.delegate(p, planning.SCOPE, planning.FEATURES, features, tags,
                                    "index", "reader")

        self.assertEqual(use(rules), ["index", "reader", "reader"])
        adverse = (3, 0, dict(coverage=99, margin=0), False, True)
        updated = policy([*history(), (adverse, [TAG])])
        self.assertEqual(use(updated), ["reader"]*3)
        self.assertEqual(use(rules), ["index", "reader", "reader"])
        for change in [dict(scope="elsewhere"), dict(contract=1), dict(rules={"unknown": None}),
                       dict(rules={TAG: rules["rules"][TAG] | dict(hits=2)})]:
            with self.subTest(change=change), self.assertRaises(Halt):
                use(rules | change)
        tags.pop()
        with self.assertRaises(Halt):
            use(rules)


class PairedPublicationTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.plant = Plant(root/"work")
        self.order = dict(
            title="催しの案内", request="各会場の案内を二組に分けてください。",
            pairs=["東館", "西館"],
            sections=[dict(heading=h, question=h+"は何ですか。")
                      for h in ("特別展示", "配布資料", "実演内容", "来場記念品")],
            sources=[dict(id="s1", origin="受付", text="配布資料は絵地図です。"),
                     dict(id="s2", origin="西館通達", text="実演内容は機織りです。"),
                     dict(id="s3", origin="解説", text="来場記念品は栞です。"),
                     dict(id="s4", origin="東館通達", text="特別展示は古時計です。"),
                     dict(id="s5", origin="検討", text="写真展は来年の候補です。")])
        self.src = root/"order.json"
        self.src.write_bytes(encode(self.order))
        self.rules = root/"rules.json"
        self.rules.write_bytes(encode(policy(history())))
        self.reader = Reader()
        self.reader.answer = dict(q2="s1", q4="s3")
        review = root/"review.json"
        rubric = dict(case=[["s4"], ["s1"], ["s2"], ["s3"]])
        review.write_bytes(encode(rubric))
        approval = dict(pin=version(rubric), order=version(self.order), key="case")
        self.options = dict(mode="revised", policy=self.rules, expected_policy=version(policy(history())),
                            review_file=review, review_pin=approval["pin"], review_key="case",
                            expected_order=approval["order"], expected_review=version(approval))

    def submit(self, name="case", **options):
        result = runtime.submit(self.plant, name, self.src, self.reader, **(self.options | options))
        self.path = self.plant.lookup(name)
        files = audit(self.path)
        if result["status"] != "Delivered":
            self.assertFalse({"permit.json", "delivery.zip"} & files.keys())
        return result

    def test_alternating_slots_share_one_reader_without_locked_evidence(self):
        row = self.submit()
        self.assertEqual((row["status"], row["calls"], row["tools"]), ("Delivered", 1, 2))
        graph = decode(read(self.path/"g2.json"))
        self.assertEqual(graph["policy"], self.options["expected_policy"])
        self.assertEqual(graph["decisions"], ["index", "reader"]*2)
        self.assertEqual(graph["steps"]["consult"]["deps"], ["extract"])
        self.assertEqual(graph["steps"]["join"]["deps"], ["extract", "consult"])
        message, = self.reader.messages
        prompt = json.loads(message["text"].splitlines()[-1])
        self.assertEqual(list(prompt["questions"]), ["q2", "q4"])
        self.assertEqual(set(prompt["sources"]), {"s1", "s3", "s5"})
        for spec in message["schema"]["properties"].values():
            self.assertEqual(set(spec["enum"]), set(prompt["sources"]))
        replay = assess.verify(self.path, self.src, self.reader.profile, **self.options)
        self.assertEqual(replay["status"], "Delivered")

    def test_reader_cannot_claim_bound_source(self):
        self.reader.answer["q4"] = "s4"
        self.assertEqual(self.submit()["reason"], "outside work contract")
        self.assertFalse((self.path/"g3.json").exists())

    def test_policy_drift_before_or_during_order(self):
        result = self.submit("unapproved", expected_policy="b"*64)
        self.assertEqual((result["reason"], result["charges"]), ("unapproved method", 0))
        generate = self.reader.generate

        def drift(*args):
            self.rules.write_bytes(read(self.rules)+b" ")
            return generate(*args)

        with patch.object(self.reader, "generate", drift):
            self.assertEqual(self.submit()["reason"], "stale policy")
        self.assertFalse((self.path/"g3.json").exists())

    def test_new_installation_cannot_reinterpret_prior_run(self):
        self.assertEqual(self.submit()["status"], "Delivered")
        before = audit(self.path)
        revised = policy(list(history())[:2])
        self.rules.write_bytes(encode(revised))
        self.options.update(expected_policy=version(revised))
        with self.assertRaises(Halt):
            assess.verify(self.path, self.src, self.reader.profile, **self.options)
        self.assertEqual(before, audit(self.path))
        self.reader.answer = dict(q1="s4", q2="s1", q3="s2", q4="s3")
        self.assertEqual(self.submit("new")["status"], "Delivered")
        self.assertEqual(decode(read(self.path/"g2.json"))["decisions"], ["reader"]*4)

    def test_pair_headings_are_part_of_checked_output(self):
        documents.validate(self.order)
        rows = documents.join(dict(q1="s4", q3="s2"), self.reader.answer, self.order)
        brief = documents.render(rows, self.order)
        data = dict(files=self.order, request=self.order["request"],
                    products={"brief.txt": brief, "evidence.json": documents.register(rows)})
        self.assertTrue(inspector.inspect(data))
        self.assertIn("◆ 東館\n\n【特別展示】", brief)
        self.assertIn("◆ 西館\n\n【実演内容】", brief)
        for replacement in ("", "◆ 東館", "◆ 別館"):
            data["products"]["brief.txt"] = brief.replace("◆ 西館", replacement)
            self.assertFalse(inspector.inspect(data))
        for change in (dict(pairs=[]), dict(pairs=["東", "東"]), dict(pairs=["東", "西\n"]),
                       dict(sections=self.order["sections"][:3])):
            with self.subTest(change=change), self.assertRaises(Halt):
                documents.validate(self.order | change)
