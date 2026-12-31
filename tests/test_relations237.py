"""Two unrelated interfaces in the draft. Only the public examples connect them."""
import unittest
from unittest.mock import patch

import test_e107 as lab
from test_construct import events
from cpe.plant import version
from cpe.studio import mapchain, runtime
from cpe.studio.lineage import Lineage


ROWS = [[1,4,8,15,18,22],[2,6,10,13,19,23],[3,7,9,11,14,20],[5,12,16,17,21,24]]


def request(rows=ROWS):
    def api(name,rule):
        return dict(name=name,purpose=name,
                    tests=[dict(args=[xs],expected=[rule(x) for x in xs]) for xs in rows])
    return dict(kind="library",linkage="dag/1",request="Report two lists in input order.",
                files={"plan.md":"Each job of 1 to 24 items occupies one tray per three items "
                       "or fraction thereof. Return occupied trays and the number of complete "
                       "pairs of empty trays on each job's separate eight-tray rack."},
                api=[api("trays",lambda x:(x+2)//3),api("pairs",lambda x:(8-(x+2)//3)//2)])


TRAYS = "def trays(xs): return [x // 3 for x in xs]"
PAIRS = "def pairs(xs): return [(8 - x) // 2 for x in xs]"
BAD = TRAYS+"\n"+PAIRS
READY = "def trays(xs): return [(x + 2) // 3 for x in xs]"
FINISH = "def pairs(xs): return [(8 - x) // 2 for x in trays(xs)]"
GOOD = READY+"\n"+FINISH


def routes(data):
    return [d["plan"]["route"] for d in data["attempts"]]


class Relations(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_original_budget_initial_request_and_success(self):
        for suffix in "ab":
            mode = "basecomposemap"+suffix
            control = "baseunit"+suffix
            self.assertEqual(runtime.allocation(mode),runtime.allocation(control))
            self.produce(control,[GOOD],request())
            first = self.messages.copy()
            data,s = self.produce(mode,[GOOD],request())
            self.assertEqual((s["status"],s["calls"],s["tools"]),("Review",1,2))
            self.assertEqual(self.messages,first)
            self.assertEqual(data["first"],data["current"])
            self.assertFalse(events(data,"relation"))

    def test_two_broken_interfaces_no_calls_new_dependency_and_full_gate(self):
        for suffix in "ab":
            order = request()
            if suffix=="b":
                order["api"].reverse()
                order["api"][0]["tests"].reverse()
            control,_ = self.produce("baseunit"+suffix,[BAD,FINISH,READY,GOOD],order)
            original = self.messages.copy()
            before = version(order)
            data,s = self.produce("basecomposemap"+suffix,[BAD],order)
            self.assertEqual(version(order),before)
            self.assertEqual(self.messages,original[:1])
            self.assertNotIn("synthesis",routes(control))
            a,b = data["attempts"]
            self.assertEqual(a["text"],control["attempts"][0]["text"])
            self.assertEqual(a["trace"]["passed"],[])
            self.assertFalse(any(v["uses"] for v in a["trace"]["calls"].values()))
            self.assertEqual((b["plan"]["route"],b["base"],b["selected"]),("synthesis",1,2))
            self.assertEqual(b["trace"]["calls"]["pairs"]["uses"],["trays"])
            self.assertEqual(b["trace"]["calls"]["trays"]["uses"],[])
            self.assertEqual((b["screen"]["checked"],b["added"],b["lost"]),(8,list(range(1,9)),[]))
            self.assertEqual((s["status"],s["calls"],s["tools"]),("Review",1,3))
            self.assertEqual(data["current"],b["text"])
            Lineage(**data["trial_graph"]).check()
            nodes = data["trial_graph"]["nodes"]
            link, = [k for k,n in nodes.items() if n["kind"]=="relation"]
            proof, = [k for k,n in nodes.items() if n["kind"]=="synthesis"]
            self.assertIn(proof,nodes[b["candidate"]]["parents"])
            self.assertIn(link,nodes[proof]["parents"])
            self.assertIn(a["decision"],nodes[link]["parents"])
            record = nodes[proof]["value"]
            self.assertEqual((record["inputs"],record["reserved"],record["product"]),
                             ([1],4,version(b["text"])))
            edit = record["edit"]
            self.assertEqual((edit["provider"],edit["target"]),("trays","pairs"))
            self.assertEqual(edit["alternative"]["state"],"absent")
            for stage in ("producer","consumer"):
                self.assertGreaterEqual(len(edit[stage]["omissions"]),2)
            self.assertEqual(edit["producer"]["components"][0]["source"]["changes"],["rounding"])
            reverse, = [r for r in nodes[link]["value"]["directions"] if r["provider"]=="pairs"]
            self.assertEqual(reverse["consumer"]["state"],"conflict")

    def test_two_failed_drafts_supply_different_operations(self):
        first = TRAYS+"\ndef pairs(xs): return [8 - x for x in xs]"
        second = "    return [x // 2 for x in xs]"
        data,s = self.produce("basecomposemapa",[first,second],request())
        a,b,c = data["attempts"]
        self.assertEqual((a["trace"]["passed"],b["trace"]["passed"]),([],[]))
        self.assertEqual(c["plan"]["route"],"synthesis")
        proof, = events(data,"synthesis")
        self.assertEqual([op["source"]["step"] for op in proof["edit"]["consumer"]["components"]],
                         [1,2])
        self.assertEqual({r["active"]:r["decision"] for r in events(data,"relation")},
                         {1:"unresolved",2:"propose"})
        self.assertEqual((s["status"],s["calls"],s["tools"]),("Review",2,4))

    def test_preserves_the_already_working_provider(self):
        d,s = self.produce("basecomposemapa",[READY+"\n"+PAIRS],request())
        a,b = d["attempts"]
        self.assertEqual((a["trace"]["passed"],b["added"]),([1,2,3,4],[5,6,7,8]))
        self.assertEqual(b["actual"]["changed"],["pairs"])
        self.assertEqual(b["units"]["trays"],a["units"]["trays"])
        proof, = events(d,"synthesis")
        self.assertEqual(proof["edit"]["retain"],1)
        self.assertNotIn("producer",proof["edit"])
        self.assertEqual((s["calls"],s["tools"],s["status"]),(1,3,"Review"))

    def test_raw_input_alternative_blocks_dependency_inference(self):
        wrong = "def pairs(xs): return [(24-x)//6 if x<0 else (8-x)//2 for x in xs]"
        d,s = self.produce("basecomposemapa",[READY+"\n"+wrong,FINISH],request())
        log, = events(d,"relation")
        forward, = [r for r in log["directions"] if r["provider"]=="trays"]
        self.assertEqual(forward["alternative"]["state"],"supported")
        self.assertNotIn("synthesis",routes(d))
        self.assertEqual((s["calls"],s["status"]),(2,"Review"))

    def test_partial_gain_from_faulty_rendering_cannot_displace_live_draft(self):
        original = mapchain.plan
        def faulty(*args):
            log,(edit,text) = original(*args)
            # Inject bad wiring after discovery. Keep the real check and decision.
            return log,(edit,READY+"\n"+PAIRS+"\n")
        replies = [BAD,FINISH,READY]
        control,_ = self.produce("baseunita",replies,request())
        messages = self.messages.copy()
        with patch.object(mapchain,"plan",faulty):
            d,s = self.produce("basecomposemapa",replies,request())
        self.assertEqual(routes(d).count("synthesis"),1)
        a,trial,retry,last = d["attempts"]
        self.assertEqual((trial["screen"]["checked"],trial["added"]),(8,[1,2,3,4]))
        self.assertEqual((trial["selected"],retry["base"]),(a["number"],a["number"]))
        self.assertEqual((last["text"],self.messages),(control["current"],messages))
        self.assertEqual((s["calls"],s["tools"],s["status"]),(3,5,"Review"))

    def test_no_candidate_from_insufficient_evidence_or_absent_operations(self):
        for order,provider,wrong in (
                (request(ROWS[:2]),READY,PAIRS),
                (request([[1,2],[2,3],[4,5],[5,1]]),READY,PAIRS),
                (request(),READY,"def pairs(xs): return xs")):
            with self.subTest(order=order["api"][0]["tests"],wrong=wrong):
                replies = [provider+"\n"+wrong,FINISH]
                self.produce("baseunitb",replies,order)
                prompts = self.messages.copy()
                d,s = self.produce("basecomposemapb",replies,order)
                self.assertNotIn("synthesis",routes(d))
                self.assertEqual(self.messages,prompts)
                self.assertEqual((s["calls"],s["tools"],s["status"]),(2,3,"Review"))

    def test_never_spend_a_reserved_writer_or_the_final_review(self):
        with patch("cpe.studio.reinvest.fits",side_effect=lambda cell,outputs,n:n==1):
            d,s = self.produce("basecomposemapa",[READY+"\n"+PAIRS,FINISH],request())
        self.assertNotIn("synthesis",routes(d))
        self.assertEqual((s["calls"],s["tools"],s["status"]),(2,3,"Review"))
