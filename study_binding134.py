"""Post-hoc intervention. Does each inferred link alone contradict the recorded model?"""
from pathlib import Path
import sys

from cpe.plant import encode, require, version
from cpe.studio import smt
from cpe.studio.lineage import Lineage
from study_outcome import receipts
from study_workshop import ordered


def isolate(root):
    output = {}
    from cpe.plant import decode, read
    for mode,rows in decode(read(root/"results.json"))["arms"].items():
        for key in rows:
            order,data,_ = receipts(root,mode,key)
            if not data:
                continue
            graph = Lineage(**data["trial_graph"])
            graph.check()
            for node in ordered(graph):
                if node["kind"]!="application":
                    continue
                obj = node["value"]
                if obj["result"]["status"]!="unsat":
                    continue
                attached = obj["assumed_mapping"]
                tail = "".join("\n(assert (= "+k+" "+v+"))" for k,v in attached.items())
                require(tail and obj["source"].endswith(tail),"binding suffix")
                base = obj["source"][:-len(tail)]
                def check(fields):
                    source = base+"".join("\n(assert (= "+k+" "+attached[k]+"))" for k in fields)
                    return smt.run(source)["status"]
                require(check([])=="sat" and check(attached)=="unsat","contrast lost")
                alone = {k:check([k]) for k in attached}
                rest = [k for k,v in alone.items() if v!="unsat"]
                output[version(node)] = dict(order=key,mode=mode,number=obj["number"],
                        single=alone,after_removing_singly_inconsistent=check(rest))
    return output


if __name__=="__main__":
    sys.stdout.buffer.write(encode(isolate(Path("records/e134"))))
