"""Per-version curves and falsification evidence. Run after studio_evidence check."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.lineage import Lineage
from study_freedom import summarize


def evolution(z, key, grade, mode):
    prefix = key+"/runs/job/"
    ticket = decode(z.read(key+".json"))
    raw = z.read(prefix+"g3.json")
    require(digest(raw)==decode(z.read(prefix+"manifest.json"))["g3.json"], "material binding")
    material = decode(raw)["material"]
    if not material:
        return dict(reason=grade["usage"]["reason"], attempted=False)
    ledger = Lineage(**material["trial_graph"])
    ledger.check()
    events = [decode(line) for line in z.read(prefix+"events.jsonl").splitlines()]
    calls = [e["details"] for e in events if e["event"]=="Inference"]
    nodes = ledger.nodes
    trials = []
    for item, stamp in zip(material["attempts"],ticket["trial_ns"],strict=True):
        num = item["number"]
        marked = grade["grades"]["trial"+str(num)]
        kept = grade["grades"]["trial"+str(item["selected"])]
        require(digest(item["text"].encode())==marked["product"] and
                ledger.get(item["candidate"])["value"]["text"]==version(item["text"]),
                "candidate binding")
        n = item["calls"]
        budget = sum(c["response"]["input"]+c["response"]["output"] if c["state"]=="ok"
                     else c.get("count",0)+c.get("maximum",0) for c in calls[:n])
        row = dict(step=num, calls=n, tools=item["tools"], tokens=budget, elapsed_ns=stamp,
                   passed=marked["passed"], selected=item["selected"], selected_pass=kept["passed"],
                   ever_pass=marked["passed"] or any(t["passed"] for t in trials))
        if "trace" in item:
            row.update(added=item["added"],lost=item["lost"],base=item["base"],
                       route=(item["plan"] or {}).get("route"),expected_impact=item["expected_impact"], actual=item["actual"],
                       passes=item["trace"]["passed"],
                       uses={k:v["uses"] for k,v in item["trace"]["calls"].items()})
        trials.append(row)
    observations, applications = {}, []
    for node in nodes.values():
        if node["kind"]=="experiment":
            case=node["value"]
            if type(case) is dict:
                observations[version(case)] = [r["report"]["status"] for r in case["runs"]]
        if node["kind"]=="projection" and node["value"]:
            proposal=node["value"]
            require(any(version(a["text"])==proposal["product"] for a in material["attempts"]),
                    "projection on unrelated product")
            applications.append(dict(case=proposal["case"], product=proposal["product"],
                                     compared=proposal["comparison"]))
    require(all(a["case"] in observations for a in applications), "unobserved case")
    routes = [d["response"]["text"] for d in calls if d["node"]=="reconsider" and d["state"]=="ok"]
    return dict(trials=trials, observations=observations, projections=applications,
                reappraisals=len(routes), submitted=bool(grade["file"]))


def study(root):
    grades = decode(read(root/"results.json"))
    costs = summarize(root)
    rows = {}
    for mode, cohort in grades["arms"].items():
        with ZipFile(root/(mode+".zip")) as z:
            rows[mode] = {key:evolution(z,key,v,mode) for key,v in cohort.items()}
    return dict(pairs=costs["pairs"], arms=rows)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]))))
