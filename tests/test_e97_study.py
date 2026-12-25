"""Synthetic production receipts, with no candidate execution or model calls."""
from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cpe.plant import Halt, version
from cpe.studio import library, prototypes
from cpe.studio.runtime import allocation
from study_library import audit_stages


class StageAudit(unittest.TestCase):
    def setUp(self):
        entries = [dict(name=k,purpose=k,tests=[dict(args=[[2,4]],expected=v)])
                   for k,v in zip(("above","below","width"),(4,2,2))]
        self.order = dict(kind="library",request="Return the requested statistics.",
                          files={"task.md":"Read pairs."},api=entries)
        stage = "def stage(xs): return max(xs)"
        responses = iter(["{}", *(f'def {e["name"]}(xs): return 0' for e in entries),
                          stage, "def finish(partial): return partial",
                          stage, "def finish(partial): return xs", "def below(xs): return min(xs)",
                          "invalid", "def width(xs): return len(xs)"])
        paid,tools = [],[]
        totals = dict(calls=0,tools=0,output_tokens=0,input_tokens=0,repairs=0,reused=0)

        def reply(action,role,message,cap):
            totals["calls"] += 1
            text = next(responses)
            paid.append(dict(node=action,call=len(paid)+len(tools),message=message,response=dict(text=text)))
            return text

        def tool(role,spec,contract,source):
            totals["tools"] += 1
            if spec==prototypes.DEVICE.spec:
                device = "prototype/1"
                result = dict(contract=version(contract),artifact=version(source),runs=2,status="unavailable")
                if source.strip()==stage:
                    matches = [contract["examples"][0]["expected"]==4]
                    result.update(status="recorded",payload=dict(observed=[4],matches=matches))
            else:
                device = "component/1"
                result = dict(verdict="Fail" if "return 0" in source else "Pass",errors=[],checked=1)
            tools.append(dict(call=len(paid)+len(tools),device=device,
                              inputs=version([contract,source]),result=deepcopy(result)))
            return result

        cell = SimpleNamespace(mode="foothold",totals=totals,tool=tool,inference_limits=allocation("foothold"))
        with patch("cpe.studio.library.rehearsal.route"):
            data = library.run(cell,self.order,reply,lambda a,b,f,c:f(),
                               lambda text:dict(verdict="Fail" if "return 0" in text else "Pass"))
        self.graph = library.Lineage(**data["trial_graph"])
        self.first,self.second = data["attempts"]
        self.paid = paid[self.first["calls"]:]
        self.tools = tools[self.first["tools"]:]

    def audit(self):
        return audit_stages(self.order,self.graph,self.first,self.second,self.paid,self.tools,self.second)

    def test_paths(self):
        result = self.audit()
        self.assertEqual([r["choice"] for r in result.values()],["compose","direct","flat"])
        self.assertEqual([r["matches"] for r in result.values()],[[True],[False],None])

    def test_reject_changed_measurement(self):
        self.tools[0]["result"]["payload"]["observed"] = [2]
        with self.assertRaises(Halt):
            self.audit()

    def test_reject_changed_fallback(self):
        event = next(x for x in self.paid if x["node"]=="fallback")
        event["response"]["text"] = "def below(xs): return 0"
        with self.assertRaises(Halt):
            self.audit()

    def test_reject_other_component(self):
        traces = self.second["stages"]
        traces["below"] = traces["above"]
        with self.assertRaises(Halt):
            self.audit()
