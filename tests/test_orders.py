import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from cpe.orders import engine, runtime
from cpe.orders.intake import resolve
from cpe.plant import Halt, Ledger, Plant, audit, decode, read

SIMPLE = "部署ごとに件数を合計してください。"
MAINT = "設備別停止集計を作成してください。"
SPEC = """# 月末の保全
## 目的
2025-02-28 の日次集計
## 要求
停止記録のない設備も含める。計画停止を除外する。
全設備の突発停止の件数と停止時間の合計（分）を集計する。0分の突発停止も件数に含める。
突発停止時間の合計が7分以上なら HIGH、1〜6分なら NORMAL、0分なら NONE と判定する。
## 納品物
- `summary.json`（UTF-8）
"""
ASSETS = {"station.csv": "equipment_id,name\nB,Beta\nA,Alpha\nC,Gamma\n",
          "log.csv": "event_id,equipment_id,kind,duration_min\n"
                     "s1,A,unplanned,7\ns2,A,planned,9\ns3,C,unplanned,0\n",
          "rules.md": SPEC}


def zipped(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name, value in files.items():
            z.writestr(name, value)
    return buffer.getvalue()


class LineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.plant = Plant(root / "plant")
        self.attachment = root / "source.zip"
        self.original = {"x.csv": "部署,件数\n総務,3\n開発,0\n総務,4\n"}

    def make(self, name="test", request=SIMPLE, files=None, ok=False, policy="auto"):
        self.attachment.write_bytes(zipped(self.original if files is None else files))
        result = runtime.submit(self.plant, name, request, self.attachment, policy)
        path = self.plant.lookup(name)
        manifest = audit(path)
        self.assertEqual(result["status"], "Delivered" if ok else "Blocked", result)
        self.assertEqual(ok, "delivery.zip" in manifest)
        return path

    def test_generic(self):
        path = self.make(ok=True)
        self.assertEqual(runtime.verify(path, self.attachment, SIMPLE)["status"], "Verified")
        with zipfile.ZipFile(path / "delivery.zip") as z:
            self.assertEqual(z.read("totals.csv").decode(), "部署,total\n総務,7\n開発,0\n")
        self.assertEqual(set(decode(read(path / "instance.json"))["nodes"]),
                         {"table", "totals.csv", "qa"})
        with self.assertRaises(Halt):
            runtime.verify(path, self.attachment, SIMPLE + "追加")
        with self.assertRaises(FileExistsError):
            runtime.submit(self.plant, "test", SIMPLE, self.attachment)

    def test_selective_plan(self):
        path = self.make(request=MAINT, files=ASSETS, ok=True)
        self.assertEqual(runtime.verify(path, self.attachment, MAINT)["status"], "Verified")
        with zipfile.ZipFile(path / "delivery.zip") as z:
            self.assertEqual(z.namelist(), ["summary.json"])
            doc = decode(z.read("summary.json"))
        self.assertEqual(doc["date"], "2025-02-28")
        self.assertEqual(doc["total_unplanned_count"], 2)
        self.assertEqual(doc["total_unplanned_minutes"], 7)
        self.assertEqual([r["priority"] for r in doc["equipment"]], ["HIGH", "NONE", "NONE"])
        self.assertNotIn("report.md", decode(read(path / "g2.json"))["steps"])

    def test_contract_drift(self):
        for old, new in (("1〜6", "11〜6"), ("1〜6", "1〜8"), ("0分なら", "10分なら"),
                         ("合計（分）", "平均（分）"), ("含める", "含めるな"),
                         ("計画停止を除外する", "計画停止を加える"),
                         ("## 納品物", "予測も追加する。\n## 納品物"),
                         ("2025-02-28", "2025-02-30"), ("UTF-8", "SJIS")):
            with self.subTest(old=old), self.assertRaises((Halt, ValueError)):
                resolve(MAINT, {**ASSETS, "rules.md": SPEC.replace(old, new)})

    def test_unsupported_policy_and_units(self):
        for clause in ["## 実行条件\n外部審査の承認後に限り提供する",
                       "## 入力\nkindはplannedが突発停止、unplannedが計画停止",
                       "## 入力\nduration_minの単位は秒"]:
            with self.assertRaises(Halt):
                resolve(MAINT, {**ASSETS, "rules.md": SPEC + clause})
        with self.assertRaises(Halt):
            resolve(MAINT, {**ASSETS, "rules.md": SPEC.replace("日次集計", "日次集計。ただしAの設備は除外")})

    def test_no_guess_or_command(self):
        for i, query in enumerate(["計画を作って", SIMPLE + "メール送信", "部署別に件数の平均を出力",
                                   "部署別に金額を合計して", "rm -rf /", ""]):
            self.make("deny" + str(i), query)
        self.make("policy", policy="override")

    def test_invalid_sources(self):
        for i, files in enumerate([{"../bad.csv": "a,b"}, {"x.md": "bad"}, {"a.csv": "\0"},
                                   {**self.original, "X.CSV": "bad"},
                                   {"t.csv": "部署,件数\nA,-1\n"}, {"x.csv": "部署,件数\n=1,2\n"},
                                   {"b.csv": b"\xff"}, {"c.csv": b"1"*200001}]):
            self.make("bad" + str(i), files=files)
        for i, row in enumerate(["s1,A,unplanned,1", "s4,Z,unplanned,4",
                                 "s4,B,other,4", "s4,A,planned,-4"]):
            self.make("event" + str(i), MAINT, {**ASSETS, "log.csv": ASSETS["log.csv"]+row+"\n"})

    def test_qa_rejects_valid_looking_wrong_output(self):
        with patch.dict(engine.TOOLS, sum=("L1", lambda *args: "部署,total\n総務,8\n開発,0\n")):
            path = self.make()
        self.assertEqual(decode(read(path / "evidence.json"))["result"]["verdict"], "Fail")
        self.assertFalse((path / "gate.json").exists())

    def test_inconclusive(self):
        with patch.dict(engine.TOOLS, verify=("QA", lambda *_: {"verdict": "Pass"})):
            self.make("invalid")
        with patch.dict(engine.TOOLS, verify=("QA", lambda *_: {"verdict": "Inconclusive",
                                                              "checked": [], "errors": []})):
            self.make("none")

    def test_stale_stop_and_proof(self):
        send = Ledger.send
        for i, case in enumerate(("source", "stop", "proof")):
            def intercept(db, *args, **kw):
                send(db, *args, **kw)
                if args[3] == "Permitted":
                    if case == "source":
                        self.attachment.write_bytes(b"changed")
                    elif case == "stop":
                        self.plant.stop_file.touch()
                    else:
                        (db.path / "evidence.json").write_bytes(b"{}")
            with patch.object(Ledger, "send", intercept):
                self.make("fault" + str(i))
            if case == "stop":
                self.plant.resume()

    def test_proof_failure(self):
        put = Ledger.put

        def fail(db, actor, kind, obj):
            if kind == "evidence":
                raise OSError("full")
            return put(db, actor, kind, obj)
        with patch.object(Ledger, "put", fail):
            path = self.make()
        self.assertFalse((path / "gate.json").exists())

    def test_replay_rejects_modified_product(self):
        path = self.make(ok=True)
        (path / "delivery.zip").write_bytes(b"corrupt")
        with self.assertRaises(Halt):
            runtime.verify(path, self.attachment, SIMPLE)
