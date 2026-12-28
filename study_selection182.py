"""Post-seal only. Score each presented assignment against independently pinned criteria."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import candidates, design, workshop
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts
from study_workshop import Lineage, ordered


def track(order,material,calls,exam):
    if not material:
        return None

    def valid(row):
        result = evaluate(order,encode(row).decode(),exam)["verdict"]
        require(result in ("Pass","Fail"),"missing independent decision")
        return result=="Pass"

    graph = Lineage(**material["trial_graph"])
    graph.check()
    final = design.read_design(order,material["current"])
    offers = []
    for node in ordered(graph):
        kind, value = node["kind"],node["value"]
        if kind=="formulation":
            result = value["result"]
            if result["status"]=="sat":
                rows = candidates.choices(order,material["first"],result)
                proposals = {k:r for k,r in rows.items() if k!="current"}
                offers.append(dict(formula=version(value["source"]),
                    valid={k:valid(r) for k,r in proposals.items()},
                    final_matches=[k for k,r in proposals.items() if r==final]))
        if kind=="use-test":
            step, = [c for c in calls if c["node"]==kind]
            msg = candidates.compact(order,workshop.experiment_prompt)
            require(msg==step["message"] and value["message"]==version(msg)
                    and value["order"]==version(order)
                    and value["files"]=={"probe.py":msg["start"]+step["response"]["text"]},
                    "test exposed to working context")
        if kind=="comparison":
            require(rows==value["rows"] and value["base"]==material["attempts"][0]["candidate"],
                    "wrong candidates")
            source = graph.get(value["program"])["value"]["files"]
            checks = {}
            for k, fields in rows.items():
                sample = value["samples"].get(k)
                checks[k] = None
                if sample:
                    obs = graph.get(sample)["value"]
                    require(sample in node["parents"] and obs["xs"]==[fields[f] for f in order["fields"]]
                            and obs["entry"]=="probe" and obs["files"]=={"probe.py":version(source["probe.py"])},
                            "observation detached from program or proposal")
                    checks[k] = candidates.boolean(obs["result"])
            choice = candidates.decide(checks)
            require(choice==value["choice"] and checks==value["checks"],"decision drift")
            chosen = rows.get(choice)
            offers[-1]["comparison"] = dict(retry=value["retry"],choice=choice,
                actual={k:valid(row) for k,row in rows.items()},
                observed={k:v and v["feasible"] for k,v in checks.items()},
                selected_valid=valid(chosen) if chosen else None,
                reflected=chosen==final if chosen else None)
    return dict(initial=valid(design.read_design(order,material["first"])),
                final=valid(final),solutions=offers,
                had_valid_offer=any(any(r["valid"].values()) for r in offers))


def report(root,private):
    grades = decode(read(root/"results.json"))
    tests = snapshot(private,grades["criteria"])
    output = {}
    for arm,items in grades["arms"].items():
        for key,grade in items.items():
            row = track(*receipts(root,arm,key),decode(tests[key+".exam.json"]))
            if row is not None:
                for name,metric in [("first","initial"),("current","final")]:
                    require(row[metric]==grade["grades"][name]["passed"],"grade drift")
            output.setdefault(key,{})[arm] = row
    return output


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]),Path(sys.argv[2]))))
