"""Bind selected tests, execution inputs and actual revisions after independent review."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio.instruments import compact
from cpe.studio.lineage import Lineage
from cpe.studio.variation import conditions
from study_outcome import receipts,trace
from study_workshop import ordered


def study(root):
    arms = decode(read(root/"results.json"))["arms"]
    result = {}
    for key in arms["outcome"]:
        source,control,ops = receipts(root,"outcome",key)
        order,study,calls = receipts(root,"varylab",key)
        require(source==order,"different order")
        checks,edits = trace(source,control,ops,arms["outcome"][key]["grades"])
        result[key] = dict(outcome=dict(estimates=checks,changes=edits))
        if not study:
            result[key]["varylab"]=None
            continue
        graph = Lineage(**study["trial_graph"])
        graph.check()
        attempts = study["attempts"]
        plans,series,steps = [],[],[]
        for node in ordered(graph):
            kind,v = node["kind"],node["value"]
            if kind=="conditions":
                require(v["cases"]==conditions(v["plan"]),"changed conditions")
                plans.append(dict(plan=v["plan"],accepted_inputs=v["cases"]))
            if kind=="contrast-series":
                design=graph.get(v["design"])["value"]
                apparatus=graph.get(v["source"])["value"]
                refs=v["measurements"]
                rows=v["rows"]
                require(apparatus["design"]==v["design"] and
                        len(refs)==len(rows)+int(not v["complete"]) and
                        (not v["complete"] or len(refs)==len(design["cases"])),"series length")
                for i,ref in enumerate(refs):
                    m=graph.get(ref)["value"]
                    require(m["entry"]=="probe" and m["xs"]==design["cases"][i] and
                            m["files"]=={"inquiry.py":version(apparatus["text"])},"unbound observation")
                    if i<len(rows):
                        require(m["result"]["ok"] and
                                version(dict(xs=m["xs"],measured=m["result"]["value"]))==version(rows[i]),
                                "changed result")
                series.append(dict(ref=version(node),complete=v["complete"],results=rows,
                    executions=len(refs),source=version(apparatus["text"])))
            if kind=="finish-review":
                d=attempts[v["version"]-1]
                require(d["candidate"] in node["parents"],"unbound review")
                steps.append(dict(review=v["review"],draft=d["number"],
                    independent_after_seal=arms["varylab"][key]["grades"]["trial"+str(d["number"])]["passed"]))
        for row in series:
            row["shown_in"]=[i for i,c in enumerate(calls,1) if row["complete"] and
                "Actual input and output pairs: "+compact(row["results"]) in c["message"]["text"]]
        result[key]["varylab"] = dict(plans=plans,series=series,steps=steps)
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path("records/e161"))))
