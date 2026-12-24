"""Synthetic investigation deliveries. No model or production orders."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cpe.plant import Halt, Ledger, Plant, audit, decode, digest, encode, read, version
from cpe.studio import packet
from cpe.studio.inspection import inspect
from exam_studio import evaluate
import studio_evidence as grading


ORDER = dict(kind="investigation", files={"a.csv": "x\n1\n"}, request="Summarize.")
REPORT = "The result is only a preliminary estimate for this sample. " * 4
PRODUCT = packet.make(REPORT, ["label", "delta"], [['North, "A"', -0.5], ["West", -3]])


class PacketInspection(unittest.TestCase):
    def rejected(self, product):
        receipt = packet.check(product)
        self.assertEqual(receipt["verdict"], "Fail")
        self.assertTrue(0 < len(str(receipt["errors"])) < 100)
        self.assertEqual(inspect(ORDER, product), receipt)
        self.assertEqual(evaluate(ORDER, product), receipt)

    def test_exact_bytes_and_review_only(self):
        table = 'label,delta\n"North, ""A""",-0.5\nWest,-3\n'
        self.assertEqual(PRODUCT.encode(), encode({"report.txt": REPORT, "table.csv": table}))
        self.assertEqual(inspect(ORDER, PRODUCT), dict(verdict="Pass", checked=3, errors=[]))
        self.assertEqual(evaluate(ORDER, PRODUCT), dict(verdict="Review", checked=3, errors=[]))
        for value in (None, {}, True, float("inf"), float("nan"), "\ud800"):
            with self.assertRaises(Halt):
                packet.make(REPORT, ["item"], [[value]])

    def test_untrusted_envelope(self):
        for value in (None, {}, "[]", "{" * 2000, "\ud800", " " * 16001, PRODUCT.strip(),
                      PRODUCT.replace("{", '{"report.txt":"",'), PRODUCT.replace("{", '{"extra":"",'),
                      PRODUCT.replace("table.csv", "../table.csv"), PRODUCT.replace("label", "\\ud800")):
            self.rejected(value)

    def test_prose(self):
        for text in ("word " * 39, "word " * 161, "123 " * 40, "日本 " * 40):
            self.rejected(packet.make(text, ["x"], [[1]]))
        for suffix in ("\x00", "\t", "\r", "\u202e", "www.example", "http://local", "example.org",
                       "<img>", "[link](x)", "**bold**", "```", "~~~", "\n# Heading"):
            self.rejected(packet.make(REPORT + suffix, ["x"], [[1]]))
        product = packet.make("word " * 160, [str(i) for i in range(10)], [["x" * 240] + [1]*9]*16)
        self.assertEqual(packet.check(product)["verdict"], "Pass")

    def test_csv_shape_and_safety(self):
        for table in ("", "x\n", "x\ny", "x\r\ny\r\n", "x\n\n", "x\ny,z\n", "x,y\na\n",
                      "x, X\na,b\n", " ,y\na,b\n", 'x\n"y"\n', 'x\n"y\n', 'x\na"b\n',
                      "x\n" + "1\n"*17, "a,b,c,d,e,f,g,h,i,j,k\n1,2,3,4,5,6,7,8,9,10,11\n"):
            self.rejected(encode({"report.txt": REPORT, "table.csv": table}).decode())
        for bad in ("=x", " +1", "-1+1", "@test", "＝x", "\t=1", "a\nb", "\ufeff=x", "x"*241):
            self.rejected(packet.make(REPORT, [bad], [["ok"]]))
            self.rejected(packet.make(REPORT, ["x"], [[bad]]))


class PacketRelease(unittest.TestCase):
    @patch.object(grading, "verify", return_value={"status": "Review"})
    def test_two_reviewers_and_one_permit_bind_all_files(self, verify):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        source = Path(tmp.name)
        room, destination = source/"room", source/"destination"
        raw = encode(ORDER)
        job = Ledger(Plant(room), "job")
        (room/"input.json").write_bytes(raw)
        job.put("L1", "g3", dict(material=dict(current=PRODUCT)))
        job.put("L3", "summary", {})
        job.put("L4", "decision", {})
        job.seal()
        (source/"k.json").write_bytes(raw)
        (source/"manifest.json").write_bytes(encode(dict(modes=["m"], orders=[dict(key="k", sha256=digest(raw))])))
        exam = source/"exam"
        exam.mkdir()
        pins = {"k.exam.md": digest(b"rubric")}
        (source/"criteria.json").write_bytes(encode(pins))
        (exam/"k.exam.md").write_bytes(b"rubric")
        code = grading.label("k", raw, PRODUCT, pins)
        display = {code: dict(input=ORDER, product=PRODUCT, rubric="rubric")}
        (source/"blind.json").write_bytes(encode(display))
        votes = [{code: dict(accept=True, reason=k)} for k in "ab"]
        for k, vote in zip("ab", votes):
            (source/f"review-{k}.json").write_bytes(encode(vote))
        grading.opinions(exam, close=True)
        def decide(reviews, shown=display):
            return grading.decide(ORDER, "k", PRODUCT, {"k.exam.md":b"rubric"}, pins, reviews, raw, shown)
        with self.assertRaisesRegex(Halt, "reviewed content mismatch"):
            decide(votes, {code: {}})
        self.assertFalse(decide(votes[:1])["passed"])
        self.assertFalse(decide([votes[0], {code: dict(accept=False, reason="unsupported")}])["passed"])
        proof = dict(**decide(votes), registry=version(pins), source=digest(raw), mode="m", key="k",
                     reviews=list(map(version, votes)), manifest=digest(read(job.path/"manifest.json")))
        file = grading.release(room, source, raw, "m", "k", proof, destination, exam)
        self.assertEqual(file, "packet.json")
        out = destination/"runs/dispatch"
        seal = audit(out)
        grading.check_dispatch(out, seal, file)
        self.assertEqual(read(out/file), PRODUCT.encode())
        for name, value in decode(PRODUCT.encode()).items():
            self.assertEqual(read(out/name), value.encode())
        events = read(out/"events.jsonl")
        self.assertEqual([e["details"]["file"] for e in map(decode, events.splitlines())
                          if e["event"] == "Delivered"], ["report.txt", "table.csv"])
        (out/"events.jsonl").write_bytes(events.replace(b"table.csv", b"report.txt"))
        with self.assertRaisesRegex(Halt, "event mismatch"):
            grading.check_dispatch(out, seal, file)
        (out/"events.jsonl").write_bytes(events.replace(seal["table.csv"].encode(), digest(b"forged").encode()))
        (out/"table.csv").write_bytes(b"forged")
        for name in ("table.csv", "events.jsonl"):
            seal[name] = digest(read(out/name))
        (out/"manifest.json").write_bytes(encode(seal))
        with self.assertRaisesRegex(Halt, "changed packet files"):
            grading.check_dispatch(out, audit(out), file)
