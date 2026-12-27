"""Post-seal trace of the effective interpretation and its use in model construction."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio.instruments import compact
from cpe.studio.lineage import Lineage
from study_workshop import ordered
from study_outcome import receipts


def study(root):
    results = {}
    for mode,keys in decode(read(root/"results.json"))["arms"].items():
        results[mode] = {}
        for key in keys:
            order,data,calls = receipts(root,mode,key)
            item = results[mode][key] = dict(translation=[],revision=None,interpretations=[])
            if not data:
                continue
            graph = Lineage(**data["trial_graph"])
            graph.check()
            prior = notes = None
            written = iter(c for c in calls if c["node"]=="constraints" and c["state"]=="ok")
            for node in ordered(graph):
                v = node["value"]
                if node["kind"]=="revision-scope":
                    require(mode=="effective" and v["order"]==version(order),"revision drift")
                    prior = version(node)
                    if v["analysis"]:
                        item["revision"] = v["analysis"]["changes"]
                if node["kind"]=="interpretation":
                    notes = v["notes"]
                    require(v["order"]==version(order),"request drift")
                    if mode=="effective" and not item["interpretations"]:
                        require(prior and prior in node["parents"],"unbound revision")
                        analysis = graph.get(prior)["value"]["analysis"]
                        require(notes==(analysis and {k:analysis[k] for k in
                                ("meaning","relations","route")}),"changed interpretation")
                    item["interpretations"].append(notes)
                if node["kind"]=="formulation":
                    c = next(written)
                    require(version(c["message"])==v["message"] and
                            version(c["response"]["text"])==v["response"],"unbound translation")
                    mapping = "Fallible design notes: " in c["message"]["text"]
                    if mapping:
                        require(notes and compact(notes) in c["message"]["text"],"changed notes")
                    item["translation"].append(dict(formula=version(v["source"]),
                        status=v["result"]["status"],meaning=version(notes) if mapping else None))
            require(next(written,None) is None,"untracked formulation")
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path("records/e159"))))
