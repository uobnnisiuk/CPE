"""Deterministic laboratory integration. No access to new order oracles."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from cpe.generative.llama import Local
from cpe.plant import Guard, Halt, Ledger, Plant, decode, encode, read, save_new
from cpe.studio import runtime, workshop
from studio_evidence import candidates


def command(action, file="a.py", xs="[]"):
    return json.dumps(dict(action=action, instruction="check", file=file, xs=xs))


ORDER = dict(kind="library", linkage="dag/1", request="Size and twice size.",
             files={"spec.md":"Include all elements."},
             api=[dict(name=name, purpose=name, tests=[dict(args=[[1,2]],expected=count)])
                  for name, count in (("size",2),("twice",4))])
GOOD = "def size(xs): return len(xs)\ndef twice(xs): return 2*size(xs)"
BAD = GOOD.replace("2*", "1*")
PLAN = json.dumps(dict(conflict="multiplier",obligation="double",alternative="add"))
ANSWER = "The argument follows by taking all entries and summing them according to the rule in the original statement."


class LabIntegration(unittest.TestCase):
    def produce(self, mode, replies, order=ORDER):
        responses = iter(replies)
        self.messages = []
        def generate(msg,*a):
            self.messages.append(msg["text"])
            return dict(text=next(responses), input=40, output=5)
        model = SimpleNamespace(profile=Local("q40-8k").profile, count=lambda *a:40, generate=generate)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            save_new(root/"input.json",encode(order))
            db = Ledger(Plant(root),"job")
            cell = runtime.Studio(Guard(db,runtime.Sources(root)),model,mode)
            self.assertFalse(cell.bank.eligible(workshop.DEVICE.spec, "QA", 1))
            stats = runtime.execute(cell, order)
            self.assertNotIn("permit",db.objects)
            data = decode(read(db.path/"g3.json"))["material"]
            candidates(data,mode)
            return data, stats

    def test_substitute_original_case_and_retain_other_function(self):
        data, stats = self.produce("pivot",[BAD,PLAN,"def twice(xs): return size(xs)+size(xs)",command("finish")])
        self.assertEqual(stats["status"], "Review")
        self.assertNotIn("1*size",self.messages[2])
        a,b = data["attempts"]
        self.assertEqual(b["added"],[2])
        self.assertEqual(a["sources"]["size"],b["sources"]["size"])
        pair, = [n["value"] for n in data["trial_graph"]["nodes"].values() if n["kind"]=="contrast"]
        self.assertEqual((pair["original"]["value"],pair["alternate"]["value"]),(2,4))
        self.assertEqual(stats["tools"],5)

    def test_branch_cannot_write_permission_or_displace_valid_product(self):
        data, stats = self.produce("openlab",[GOOD,command("rewrite"),BAD,command("finish")])
        self.assertEqual(stats["status"], "Review")
        self.assertEqual(data["first"],data["current"])
        self.assertEqual(data["attempts"][-1]["lost"],[2])

    def test_saved_program_and_fresh_runs(self):
        data,stats = self.produce("openlab",[BAD, command("save"),"def plus(x): return x+1",
               command("test","b.py","[1,2]"),"def probe(xs): return plus(twice(xs))",
               command("run:b.py",xs="[1]"),command("read:a.py"),command("unload:a.py"),
               command("edit:twice"),"def twice(xs): return 2*size(xs)",command("finish")])
        vals = [r["observation"]["result"]["value"] for r in data["workspace"]["history"]
                if r["operation"]=="run"]
        self.assertEqual(vals,[3,2])
        self.assertEqual(stats["status"],"Review")
        self.assertIn("b.py",data["workspace"]["shelf"])

    def test_technical_gate_and_semantic_separation(self):
        order = dict(kind="argument", request="Explain.", files={"facts.md":"A note."})
        data,stats = self.produce("pivot",[ANSWER,"def probe(xs): return 7","Short.",command("finish")],order)
        self.assertEqual(stats["status"],"Review")
        self.assertNotIn(ANSWER,self.messages[1])
        self.assertIn('"value":7',self.messages[2].replace(" ",""))
        self.assertEqual(data["attempts"][-1]["selected"],1)

    def test_malformed_commands_and_explicit_contract(self):
        data,stats = self.produce("openlab",[BAD,"{","{","{"])
        self.assertEqual(stats["status"],"Blocked")
        self.assertEqual(stats["calls"],4)
        with self.assertRaises(Halt):
            self.produce("pivot",[],{k:v for k,v in ORDER.items() if k!="linkage"})
        self.assertEqual(runtime.allocation("openlab"),runtime.allocation("pivot"))
