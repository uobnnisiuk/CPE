import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from cpe.generative.llama import Local
from cpe.plant import Guard, Ledger, Plant, decode, encode, read, save_new
from cpe.studio import crosscheck, linked_worker, runtime


class CrossCheck(unittest.TestCase):
    order = dict(kind="library",request="Compute sizes.",linkage="dag/1",
                 files={"spec.md":"Same list of integers."},
                 api=[dict(name="size",purpose="Length",
                           tests=[dict(args=[[3]],expected=1)]),
                      dict(name="twice",purpose="Double the length",
                           tests=[dict(args=[[]],expected=0)])])
    draft = "def size(xs): return len(xs)\ndef twice(xs): return size(xs)"
    idea = dict(row="1",reason="computed value differs",decision="repair",
                target="twice",expected="2")

    def test_readout_and_scope(self):
        data = crosscheck.sample(self.order, self.draft)
        self.assertEqual(data["rows"]["1"]["outputs"], {"size":1,"twice":1})
        for override in [dict(row="2"),dict(expected="1"),dict(expected="1.5"),
                         dict(expected="null"),dict(expected="{}"),dict(target="missing")]:
            self.assertIsNone(crosscheck.propose(self.order,data,
                              lambda *a:json.dumps(dict(self.idea,**override))))
        self.assertFalse(crosscheck.realized(dict(row="1",target="twice",
                         observation=dict(xs=[]),prediction=1),data))

    def test_denied(self):
        for source in ["def size(xs): return size(xs)", "def size(xs): return open('x')",
                       "def size(xs): xs.append(1); return len(xs)", "import os",
                       "def size(xs): return [[1]]"]:
            self.assertIsNone(linked_worker.sample(source,dict(names=["size"],probes=[[2]])))

    def test_restore_or_expand(self):
        for patch, selected in [("size(xs)",1),("size(xs)+1",1),("2*size(xs)",2)]:
            with TemporaryDirectory() as tmp:
                root = Path(tmp)
                answers = iter([self.draft,json.dumps(self.idea),"def twice(xs): return "+patch])
                model = SimpleNamespace(profile=Local("q40-8k").profile, count=lambda *a:40,
                                        generate=lambda *a:dict(text=next(answers),input=40,output=5))
                save_new(root/"input.json",encode(self.order))
                db = Ledger(Plant(root),"job")
                cell = runtime.Studio(Guard(db,runtime.Sources(root)),model,"crosscheck")
                stats = runtime.execute(cell,self.order)
                self.assertEqual(stats["status"],"Review",stats)
                self.assertNotIn("permit",db.objects)
                rows = decode(read(db.path/"g3.json"))["material"]["attempts"]
                self.assertEqual(rows[-1]["selected"], selected)
                self.assertEqual(rows[0]["sources"]["size"],rows[1]["sources"]["size"])

    def test_blind_prediction_no_target_value(self):
        from copy import deepcopy
        probe = crosscheck.sample(self.order,self.draft)
        self.assertIsNone(crosscheck.contrast(None,probe))
        state = dict(actual=dict(changed=["twice"]),trace=dict(calls={}))
        prompts = []
        def respond(action, role, message, budget):
            prompts.append(json.dumps(message))
            return json.dumps(dict(rule="multiply",predict={"1":2}))
        wrong = deepcopy(probe)
        wrong["rows"]["1"]["outputs"]["twice"]=345654
        issue = crosscheck.predict(self.order,wrong,state,respond)
        self.assertNotIn("345654",prompts[0])
        self.assertEqual(crosscheck.contrast(issue,wrong)["prediction"],2)
        wrong["rows"]["1"]["outputs"]["twice"]=2
        self.assertIsNone(crosscheck.contrast(issue,wrong))
        self.assertEqual(crosscheck.predict(self.order,wrong,state,respond),issue)
        self.assertEqual(prompts[0],prompts[1])
        self.assertIsNone(crosscheck.predict(self.order,wrong,state,
                          lambda *a: json.dumps(dict(rule="x",predict={"1":True}))))

    def test_joint_output_contradicts_hidden_projection(self):
        order = dict(self.order)
        answers = iter([self.draft,json.dumps(dict(rule="double",predict={"1":2})),
                        "def twice(xs): return 2*size(xs)"])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = SimpleNamespace(profile=Local("q40-8k").profile, count=lambda *a:40,
                                    generate=lambda *a:dict(text=next(answers),input=40,output=5))
            save_new(root/"input.json",encode(order))
            db = Ledger(Plant(root),"job")
            cell = runtime.Studio(Guard(db,runtime.Sources(root)),model,"anticipate")
            self.assertEqual(runtime.execute(cell,order)["status"],"Review")
            self.assertNotIn("permit",db.objects)
            a,b = decode(read(db.path/"g3.json"))["material"]["attempts"]
            self.assertEqual(b["selected"],2)
            self.assertEqual(a["sources"]["size"],b["sources"]["size"])

    def test_alternative_must_change_behavior_and_be_chosen(self):
        before = crosscheck.sample(self.order,self.draft)
        after = crosscheck.sample(self.order,self.draft.replace("return size(xs)", "return size(xs)*2"))
        state = dict(actual=dict(changed=["twice"]),trace=dict(calls={}))
        plan = crosscheck.alternative(self.order,before,state)
        self.assertEqual(plan["target"], "twice")
        self.assertNotIn("twice",plan["context"]["1"]["observations"])
        def choose(verb):
            return lambda *args: json.dumps(dict(choice=verb,reason="alternative"))
        self.assertFalse(crosscheck.compare_versions(self.order,plan,before,None)["replace"])
        self.assertFalse(crosscheck.compare_versions(self.order,plan,None,None)["replace"])
        unsure = crosscheck.compare_versions(self.order,plan,after,choose("unsure"))
        self.assertFalse(unsure["replace"])
        choice = unsure["alternative"]
        self.assertEqual(unsure["differences"]["1"][choice],2)
        self.assertTrue(crosscheck.compare_versions(self.order,plan,after,choose(choice))["replace"])

    def test_independent_code_then_observation_choice(self):
        first = self.draft+"  # FIRST_IMPL"
        def produce(message, limit, seed, timeout):
            prompt = message["text"]
            if "Develop this function independently" in prompt:
                self.assertNotIn("FIRST_IMPL",prompt)
                body = "def twice(xs): return 2*size(xs)"
            elif "two candidate implementations" in prompt:
                self.assertNotIn("FIRST_IMPL",prompt)
                groups = json.loads(prompt.split("Differences: ")[-1])
                better = "A" if groups["1"]["A"]==2 else "B"
                body = json.dumps(dict(reason="Double the size",choice=better))
            else:
                body = first
            return dict(text=body,input=40,output=5)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = SimpleNamespace(profile=Local("q40-8k").profile,count=lambda *a:40,generate=produce)
            save_new(root/"input.json",encode(self.order))
            db = Ledger(Plant(root),"job")
            cell = runtime.Studio(Guard(db,runtime.Sources(root)),model,"parallelview")
            self.assertEqual(runtime.execute(cell,self.order)["status"],"Review")
            a,b = decode(read(db.path/"g3.json"))["material"]["attempts"]
            self.assertEqual((a["selected"],b["selected"]),(1,2))
            self.assertNotIn("permit",db.objects)
