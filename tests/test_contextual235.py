"""A rejected source may donate an expression, never an executable oracle."""
import unittest
from unittest.mock import patch

import test_e107 as lab
from test_construct import events
from cpe.plant import version
from cpe.studio import contextual, runtime
from cpe.studio.lineage import Lineage


ORDER = dict(kind="library",linkage="dag/1",request="Report the reading on each dial and the number of dials.",
             files={"rules.md":"Nonpositive dials read zero. Otherwise add one to twice the input, "
                    "then take the integer quotient by three. Preserve order."},
             api=[dict(name="readings",purpose="List the individual readings.",
                       tests=[dict(args=[[1]],expected=[1]),dict(args=[[2,3]],expected=[1,2]),
                              dict(args=[[-1,0]],expected=[0,0])]),
                  dict(name="size",purpose="Count all entries.",tests=[dict(args=[[1,2]],expected=2)])])

COUNT = "def size(xs): return len(xs)"
REFUSED = """def readings(xs):
    def one(value):
        if value <= 0:
            return 0
        scaled = value * 2
        level = (scaled + 1) // 3
        return level
    return [one(v) for v in xs]
"""+COUNT
LOOP = """def readings(xs):
    out = []
    for item in xs:
        if item <= 0:
            out.append(0)
        else:
            units = item * 2
            result = units // 3
            out.append(result)
    return out"""
ACTIVE = LOOP+"\n"+COUNT
FIX = LOOP.replace("units // 3","(units + 1) // 3")
GOOD = FIX+"\n"+COUNT


def routes(data):
    return [d["plan"]["route"] for d in data["attempts"]]


class Contextual(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_no_processing_needed_after_a_pass(self):
        for b in "ab":
            style = "basecontextual"+b
            self.assertEqual(runtime.allocation(style),runtime.allocation("baseunit"+b))
            for replies in ([GOOD],[REFUSED,GOOD]):
                data,s = self.produce(style,replies,ORDER)
                self.assertEqual((s["status"],s["calls"],s["tools"]),("Review",len(replies),len(replies)+1))
                self.assertNotIn("transplant",routes(data))
                self.assertFalse(events(data,"opportunity"))

    def test_per_item_rename_guard_and_reinspection(self):
        for b in "ab":
            control,_ = self.produce("baseunit"+b,[REFUSED,ACTIVE,FIX],ORDER)
            ordinary = self.messages.copy()
            data,s = self.produce("basecontextual"+b,[REFUSED,ACTIVE],ORDER)
            self.assertEqual(self.messages,ordinary[:2])
            a,live,c = data["attempts"]
            self.assertEqual([d["text"] for d in (a,live)],
                             [d["text"] for d in control["attempts"][:2]])
            self.assertEqual(a["text"].strip(),REFUSED)
            self.assertFalse(a["units"])
            self.assertEqual(a["screen"]["checked"],0)
            self.assertEqual((c["plan"]["route"],c["calls"],c["base"],c["selected"]),
                             ("transplant",2,2,3))
            self.assertEqual((c["added"],c["lost"],c["screen"]["checked"]),([1],[],4))
            self.assertEqual(c["actual"]["changed"],["readings"])
            self.assertEqual(c["units"]["size"],live["units"]["size"])
            self.assertIn("(units + 1) // 3",c["units"]["readings"])
            self.assertNotIn("scaled",data["current"])
            self.assertNotIn("def one(",data["current"])
            self.assertEqual((s["status"],s["calls"],s["tools"]),("Review",2,4))
            Lineage(**data["trial_graph"]).check()
            opportunity, = events(data,"opportunity")
            self.assertEqual((opportunity["decision"],opportunity["failed"]),("propose",[1]))
            proof, = events(data,"transplant")
            self.assertEqual((proof["inputs"],proof["reserved"],proof["product"]),([2,1],3,version(c["text"])))
            edit = proof["edit"]
            self.assertEqual((edit["unit"],edit["source_name"],edit["target_name"]),
                             ("readings","scaled","units"))
            nodes = data["trial_graph"]["nodes"]
            ref, = [k for k,v in nodes.items() if v["kind"]=="transplant"]
            self.assertIn(ref,nodes[c["candidate"]]["parents"])
            for parent in (live["decision"],a["decision"],live["sources"]["readings"]):
                self.assertIn(parent,nodes[ref]["parents"])
            # Replay the match with only the interface names and public outcomes.
            bare = dict(kind="library",linkage="dag/1",api=[dict(name=p["name"]) for p in ORDER["api"]])
            log,(_,again,text) = contextual.match(bare,live,[a],{a["text"],live["text"]})
            self.assertEqual((log["decision"],again["proposed"],text),("propose",edit["proposed"],c["text"]))

    def test_partial_improvement_cannot_replace_a_working_parent(self):
        partial = ACTIVE.replace("out.append(0)","out.append(-1)")
        control,_ = self.produce("baseunita",[REFUSED,partial,FIX],ORDER)
        messages = self.messages.copy()
        data,s = self.produce("basecontextuala",[REFUSED,partial,FIX],ORDER)
        self.assertEqual(self.messages,messages)
        self.assertEqual(routes(data).count("transplant"),1)
        a,base,side,last = data["attempts"]
        self.assertEqual((side["added"],side["lost"],side["selected"]),([1],[],base["number"]))
        self.assertEqual(last["base"],base["number"])
        self.assertEqual(control["current"],data["current"])
        self.assertEqual((s["status"],s["calls"],s["tools"]),("Review",3,5))

    def test_refused_change_does_not_displace_fifth_slot_or_repeat(self):
        replies = [REFUSED.replace("scaled + 1","scaled + 4"),ACTIVE,LOOP,LOOP,GOOD]
        control,_ = self.produce("baseunitb",replies,ORDER)
        sent = self.messages.copy()
        data,s = self.produce("basecontextualb",replies,ORDER)
        self.assertEqual(self.messages,sent)
        self.assertEqual(routes(data).count("transplant"),1)
        self.assertEqual(data["attempts"][2]["selected"],2)
        self.assertEqual(control["current"],data["current"])
        self.assertEqual((s["calls"],s["tools"],s["status"]),(5,7,"Review"))

    def test_older_executable_loop_can_supply_a_better_expression(self):
        earlier = GOOD.replace("out.append(result)","out.append(result + 10)")
        data,s = self.produce("basecontextuala",[earlier,LOOP],ORDER)
        first,live,end = data["attempts"]
        self.assertEqual(first["screen"]["checked"],4)
        self.assertEqual((live["selected"],end["base"]),(2,2))
        self.assertEqual(end["plan"]["route"],"transplant")
        self.assertNotIn("result + 10",end["text"])
        self.assertEqual((s["status"],s["calls"]),("Review",2))

    def test_reserve_all_remaining_writers_and_qa_before_trial(self):
        with patch("cpe.studio.reinvest.fits",side_effect=lambda cell,outputs,n:n==1):
            data,s = self.produce("basecontextuala",[REFUSED,ACTIVE,FIX],ORDER)
        self.assertEqual((s["calls"],s["tools"],s["status"]),(3,4,"Review"))
        self.assertNotIn("transplant",routes(data))

    def test_multiple_unresolved_interfaces_defer_until_one_remains(self):
        # A local edit to the independent, first-in-order amount function
        # leaves the independent writer's reading calculation untouched.
        order = dict(ORDER,api=[ORDER["api"][0],dict(ORDER["api"][1],name="amount")])
        refused = REFUSED.replace("size","amount")
        active = ACTIVE.replace(COUNT,"def amount(xs): return 0")
        replies = [refused,active,"    return len(xs)"]
        self.produce("baseunita",replies+[FIX],order)
        ordinary = self.messages.copy()
        data,s = self.produce("basecontextuala",replies,order)
        self.assertEqual(self.messages,ordinary[:3])
        self.assertIn("def amount(xs)",self.messages[2])
        decisions = {v["active"]:v["decision"] for v in events(data,"opportunity")}
        self.assertEqual(decisions,{2:"defer",3:"propose"})
        proof, = events(data,"transplant")
        self.assertEqual((proof["active"],proof["reserved"]),(3,2))
        self.assertEqual((s["calls"],s["tools"],s["status"]),(3,5,"Review"))

        # With no writer left, try once but never install a partial repair.
        replies = [refused,active,"    return 0","    return 0",active]
        data,s = self.produce("basecontextuala",replies,order)
        proof, = events(data,"transplant")
        self.assertEqual((proof["active"],proof["reserved"]),(5,0))
        self.assertEqual(data["attempts"][-1]["selected"],5)
        self.assertEqual((s["calls"],s["tools"],s["status"]),(5,7,"Blocked"))

    def test_upstream_hypothesis_is_not_permission_to_edit_downstream(self):
        for donor,role in ((REFUSED.replace("value <= 0","value < 0"),"condition"),
                           (REFUSED.replace("scaled","units").replace("value * 2","value * 3"),"transform")):
            data,_ = self.produce("basecontextualb",[donor,ACTIVE,FIX],ORDER)
            edit = events(data,"transplant")[0]["edit"]
            self.assertEqual((edit["role"],edit["target_name"]),(role,"item"))
            self.assertIn("result = units // 3",data["attempts"][2]["text"])
            self.assertEqual(data["attempts"][2]["selected"],2)

    def test_conflicting_rejected_formulas_are_not_resolved_by_order(self):
        other = REFUSED.replace("scaled + 1","scaled + 2")
        for a,b in ((REFUSED,other),(other,REFUSED)):
            data,_ = self.produce("basecontextuala",[a,b,ACTIVE,FIX],ORDER)
            self.assertNotIn("transplant",routes(data))
            op, = events(data,"opportunity")
            self.assertEqual(op["decision"],"ambiguous")

    def test_refuse_different_guard_source_mapping_and_bindings(self):
        variants = (
            REFUSED.replace("value <= 0","not (value > 0)"),
            REFUSED.replace("for v in xs","for v in sorted(xs)"),
            REFUSED.replace("one(v)","one(v + 1)"),
            REFUSED.replace("for v in xs","for v in xs if v > 0"),
            REFUSED.replace("def readings","def size").replace(COUNT,"def readings(xs): return []"),
            REFUSED.replace("scaled","units").replace("value * 2","-value"),
            REFUSED.replace("scaled = value * 2","scaled = value * 2\n        scaled = value + 2"),
            REFUSED.replace("return level","level = 1\n        return level"),
        )
        for donor in variants:
            with self.subTest(donor=donor):
                data,s = self.produce("basecontextualb",[donor,ACTIVE,FIX],ORDER)
                self.assertNotIn("transplant",routes(data))
                self.assertEqual((s["status"],s["calls"],s["tools"]),("Review",3,4))

    def test_ambiguous_helper_binding_and_input_mutation_are_not_maps(self):
        for header in ("extra, /, value", "value, *, extra", "value=10", "value: int", "*value"):
            with self.subTest(header=header):
                text = REFUSED.replace("def one(value)", "def one("+header+")")
                self.assertFalse(contextual.index(dict(text=text),{"readings"}))
        for before in ("xs.pop()", "xs[0] = 3", "xs = xs[1:]", "alias = xs\n    alias.sort()"):
            for text in (REFUSED,ACTIVE):
                with self.subTest(prefix=before, helper=text==REFUSED):
                    source = text.replace("def readings(xs):","def readings(xs):\n    "+before)
                    self.assertFalse(contextual.index(dict(text=source),{"readings"}))

    def test_clipped_index_cannot_justify_unique_match(self):
        body = "".join("        x"+str(i)+" = item + "+str(i)+"\n" for i in range(24))
        text = "def readings(xs):\n    for item in xs:\n"+body+"    return []\n"
        self.assertFalse(contextual.index(dict(text=text),{"readings"}))
