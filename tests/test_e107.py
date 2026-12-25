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


SIDE = json.dumps(dict(assumption="multiplier",design="use addition",prediction="four"))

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

    def test_free_action_observes_same_entry_and_empty_optional_fields(self):
        decision = json.dumps(dict(action="trace:twice",instruction="",file="b.py",xs="[1]"))
        data,_ = self.produce("openlab",[GOOD,decision,command("finish")])
        m, = [n["value"] for n in data["trial_graph"]["nodes"].values()
              if n["kind"]=="measurement"]
        self.assertEqual((m["entry"],m["result"]["value"]),("twice",2))

    def test_transfer_of_two_executable_files(self):
        data,stats = self.produce("pivot",[BAD,PLAN,"def twice(xs): return 0",
                              command("save"),"def size(xs): return len(xs)",
                              command("save","b.py"),"def twice(xs): return size(xs)*2",
                              command("bundle"), command("finish")])
        self.assertEqual(stats["status"], "Review")
        for n,row in enumerate(data["attempts"],1):
            self.assertEqual(row["text"],data["workspace"]["shelf"]["v"+str(n)])
        self.assertEqual(data["attempts"][-1]["plan"]["route"],"bundle")
        self.assertEqual(len([n for n in data["trial_graph"]["nodes"].values()
                              if n["kind"]=="assembly"]),1)

    def test_side_result_needs_main_integration(self):
        source = GOOD.replace("2*size(xs)","len(xs)+len(xs)")
        data,stats = self.produce("relay",[BAD,SIDE,source,command("finish")])
        self.assertEqual((data["current"],stats["status"]),(data["first"], "Blocked"))
        self.assertIn('"added":[2]', self.messages[3])
        self.assertNotIn("len(xs)+len(xs)",self.messages[3])
        self.assertNotIn("multiplier",self.messages[3])
        data,stats = self.produce("relay",[BAD,SIDE,source,command("read:v2"),
                               command("restore:v2"),command("finish")])
        self.assertIn("len(xs)+len(xs)",self.messages[4])
        self.assertEqual([i["selected"] for i in data["attempts"]],[1,1,3])
        self.assertEqual(data["current"],source+"\n")
        self.assertEqual(stats["tools"],4)
        self.assertEqual(stats["status"],"Review")

    def test_fork_returns_nothing_on_repeat_but_can_show_detail(self):
        failed = BAD.replace("1*size(xs)","0")
        for mode in ("relay","fullview"):
            data,_ = self.produce(mode,[BAD,SIDE,failed,BAD,command("finish")])
            view, = [n["value"] for n in data["trial_graph"]["nodes"].values()
                     if n["kind"]=="transfer"]
            self.assertEqual(view["control"],dict(calls=3,input=120,output=15,tools=3,
                             scope="public examples only, independent assessment pending",
                             status="finished",versions=[2,3]))
            self.assertEqual("multiplier" in self.messages[4],mode=="fullview")
            self.assertEqual("return 0" in self.messages[4],mode=="fullview")
            self.assertEqual(bool(view["packet"]),mode=="fullview")
            self.assertEqual([i["selected"] for i in data["attempts"]],[1,1,1])
            self.assertNotIn("1*size",self.messages[1])
            self.assertNotIn("1*size",self.messages[2])
            self.assertNotIn("1*size",self.messages[3])
            self.assertIn("observed",self.messages[3])
            self.assertEqual(runtime.allocation(mode),runtime.allocation("openlab"))

    def test_partial_gain_transmits_loss_and_excludes_other_sources(self):
        variant = "def size(xs): return 0\ndef twice(xs): return 2*len(xs)"
        data,_ = self.produce("relay",[BAD,SIDE,variant,"",command("finish")])
        self.assertIn('"lost_or_unobserved":[1]', self.messages[-1])
        self.assertNotIn("return 0",self.messages[-1])
        self.assertIn('"status":"incomplete"',self.messages[-1])
        self.assertEqual(data["current"],BAD+"\n")

    def test_unnecessary_fork_skipped(self):
        for mode in ("relay","fullview"):
            data,stats = self.produce(mode,[GOOD,command("finish")])
            self.assertEqual(stats["calls"],2)
            self.assertFalse(any(n["kind"]=="transfer" for n in data["trial_graph"]["nodes"].values()))

    def test_bad_optional_reply_preserves_active_version(self):
        data,stats = self.produce("openlab",[GOOD,command("rewrite"),"",command("finish")])
        self.assertEqual(stats["status"],"Review")
        self.assertEqual(data["first"],data["current"])
        self.assertEqual(data["workspace"]["history"][-1]["operation"],"refused")

    def test_lossy_return_is_labelled(self):
        long = "# "+"x"*5700+"\n"+GOOD
        data,_ = self.produce("fullview",[BAD,SIDE,long,command("finish")])
        view, = [n["value"] for n in data["trial_graph"]["nodes"].values()
                  if n["kind"]=="transfer"]
        self.assertTrue(view["cut"])
        self.assertGreater(view["available"],len(view["packet"]))
        self.assertIn("[omitted]",self.messages[-1])
        self.assertEqual(data["attempts"][1]["text"],long+"\n")

    def test_inspect_and_resume_independent_experiment(self):
        order = dict(kind="argument",request="Explain.",files={"notes.md":"Check."})
        probe = "def probe(xs): return 4101"
        first = json.dumps(dict(choice="withhold",inference="secret",scope="trial",uncertain="all"))
        second = json.dumps(dict(choice="report",inference="changed",scope="trial",uncertain="limits"))
        data,stats = self.produce("steer",[ANSWER,command("investigate"),probe,first,
            command("follow:b1"),probe+"+1",second,command("detail:b1"),command("finish")],order)
        self.assertNotIn(ANSWER,self.messages[2])
        self.assertNotIn("secret",self.messages[4])
        self.assertNotIn("4101",self.messages[4])
        self.assertIn('"state":"observed"',self.messages[4])
        self.assertIn("4101",self.messages[5])
        self.assertNotIn(ANSWER,self.messages[5])
        self.assertIn("unverified",self.messages[7])
        self.assertIn("4102",self.messages[7])
        self.assertIn("4101+1",self.messages[8])
        self.assertEqual((stats["calls"],stats["tools"]),(9,4))
        self.assertEqual(data["current"],data["first"])
        self.assertEqual(runtime.allocation("steer"),runtime.allocation("openlab"))

    def test_failed_measurement_is_not_a_claim(self):
        data,stats = self.produce("steer",[ANSWER,command("investigate"),"not python",
                                  command("finish")],dict(kind="argument",request="Explain.",
                                                         files={"a.md":"note"}))
        self.assertIn("failed to measure",self.messages[-1])
        self.assertNotIn("not python",self.messages[-1])
        self.assertEqual(stats["calls"],4)
        self.assertFalse([v for v in data["workspace"]["history"] if v["operation"]=="tentative"])

    def test_graft_rechecks_then_rebuilds_from_the_working_version(self):
        wrong = "def size(xs): return 0\ndef twice(xs): return 0"
        proposal = json.dumps(dict(gap="ignores size",method="reuse size",preserve="size"))
        data,stats = self.produce("graft",[wrong,SIDE,BAD,BAD,proposal,
                  "def twice(xs): return size(xs)+size(xs)",command("finish")])
        rows = data["attempts"]
        self.assertEqual([t["selected"] for t in rows],[1,1,1,4,5])
        self.assertEqual(rows[3]["text"],rows[1]["text"])
        self.assertEqual(rows[3]["tools"],rows[2]["tools"]+1)
        self.assertEqual(rows[4]["sources"]["size"],rows[3]["sources"]["size"])
        self.assertEqual((stats["calls"],stats["status"]),(7,"Review"))
        self.assertEqual(runtime.allocation("graft"),runtime.allocation("relay"))

    def test_graft_never_trades_a_pass_for_another(self):
        variant = "def size(xs): return 0\ndef twice(xs): return 2*len(xs)"
        data,stats = self.produce("graft",[BAD,SIDE,variant,variant,command("finish")])
        self.assertEqual([t["selected"] for t in data["attempts"]],[1,1,1])
        self.assertEqual(stats["status"],"Blocked")

    def test_bound_controls_only_entry_signature(self):
        order = dict(kind="argument",request="Explain.",files={"a.md":"Note."})
        answer = json.dumps(dict(choice="report",inference="a claim",scope="one trial",uncertain="all"))
        data,_ = self.produce("bound",[ANSWER,command("investigate"),"    return 310",
                                       answer,command("finish")],order)
        self.assertIn("310",self.messages[4])
        self.assertEqual(data["first"],data["current"])
        self.assertEqual(runtime.allocation("steer"),runtime.allocation("bound"))
        data,_ = self.produce("bound",[ANSWER,command("investigate"),"    import sys",
                                       command("finish")],order)
        self.assertIn("failed to measure",self.messages[-1])
