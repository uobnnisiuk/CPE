"""Cross-task diagnostics from released receipts. No model, hidden examples or answer matching."""
from collections import Counter
from pathlib import Path
import json
from zipfile import ZipFile

from cpe.plant import decode, read, require
from study_studio import summarize


def audit_traces(root):
    measures = {}
    totals = Counter()
    reviews = {}
    for era in (45, 46, 47, 48):
        base = root/f"records/e{era}"
        data = decode(read(base/"results.json"))
        paired = summarize(base)
        for mode, counts in paired["totals"].items():
            totals.update({k: v for k, v in counts.items() if type(v) is int})
            totals["delivered"] += len(counts["delivered"])
            totals["first_success"] += len(counts["initial_pass"])
            with ZipFile(base/(mode+".zip")) as log:
                for key, receipt in data["arms"][mode].items():
                    who = f"e{era}/{mode}/{key}"
                    path = key+"/runs/job/"
                    events = [decode(line) for line in log.read(path+"events.jsonl").splitlines()]
                    body = decode(log.read(path+"g3.json"))["material"]
                    kind = decode(log.read(key+"/input.json"))["kind"]
                    calls = [e["details"] for e in events if e["event"] == "Inference"]
                    completed = [e["details"]["result"] for e in events
                                 if e["event"] == "Tool" and e["details"]["device"] == "challenge/1"]
                    outcomes = receipt["grades"]
                    passes = receipt["usage"]["status"] == "Review"
                    shipped = bool(receipt["file"])
                    require(not shipped or (passes and outcomes["current"]["passed"]), "unqualified")
                    totals["technical_pass"] += int(passes)
                    if passes and not shipped:
                        totals["withheld"] += 1
                    for decision in outcomes.values():
                        if decision["votes"]:
                            k = era, key, decision["product"]
                            vote = tuple(decision["votes"])
                            require(reviews.setdefault(k, vote) == vote, "review changed")
                    route = [e["details"]["proposal"]["action"] for e in events if e["event"] == "Route"]
                    probe = "no returned observation"
                    if completed:
                        observation = completed[-1]
                        if kind == "argument":
                            probe = observation["observed"]["status"]
                        elif kind == "writing":
                            probe = "hits" if any(observation["matches"].values()) else "no hits"
                        else:
                            probe = "comparison" if "draft" in observation else "original"
                    measures[who] = dict(kind=kind, inference_nodes=[r["node"] for r in calls], probe=probe,
                                         proposed=route, changed=body["changed"] if body else None,
                                         initial=outcomes.get("first", {}).get("passed"),
                                         technical=passes, delivered=shipped)
    totals.update(dict(distinct_semantic_reviews=len(reviews),
                       discordant=sum(a != b for a, b in reviews.values())))
    return dict(orders=measures, workload=dict(totals))


if __name__ == "__main__":
    print(json.dumps(audit_traces(Path(__file__).parent), sort_keys=True, indent=2))
