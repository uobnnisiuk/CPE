"""Follow a proposed scope from its source through inspection and actual replacement."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio.instruments import compact
from cpe.studio.lineage import Lineage
from study_outcome import trace,receipts
from study_workshop import ordered


def study(root):
    arms = decode(read(root/"results.json"))["arms"]
    result = {}
    for key in arms["outcome"]:
        rows = result[key] = {}
        first = set()
        for mode in ("outcome","sharedtext"):
            order,data,calls = receipts(root,mode,key)
            checks,edits = trace(order,data,calls,arms[mode][key]["grades"])
            row = rows[mode] = dict(checks=checks,edits=edits,anchor=None,supplied=[])
            if not data:
                continue
            first.add(version(data["attempts"][0]["text"]))
            graph = Lineage(**data["trial_graph"])
            plan = None
            for node in ordered(graph):
                if node["kind"]=="model-choice":
                    plan = node["value"]["plan"]
                    row["method"] = plan and plan["method"]
                if node["kind"]!="rule-source":
                    continue
                require(mode=="sharedtext" and plan and plan["method"]=="direct","unexpected route")
                quote = plan["anchor"].strip()
                hits = [k for k,v in order["files"].items() if len(quote)>=6 and quote in v]
                require(node["value"]==dict(matched=hits,request=version(order)),"source drift")
                row["anchor"] = dict(quote=quote,matches=hits)
                if len(hits)!=1:
                    continue
                evidence = dict(source=hits[0],excerpt=quote,applies=plan["applies"],
                                outside=plan["outside"])
                token = compact(evidence).replace("<|","< |")
                row["supplied"] = [c["node"] for c in calls if token in c["message"]["text"]]
                require(row["supplied"].count("use")>=len(checks) and
                        row["supplied"].count("fresh")>=len(edits),"missing evidence")
        require(len(first)==1,"different first drafts")
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path("records/e156"))))
