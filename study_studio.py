"""Paired outcomes for one frozen campaign. First execute its matching tag's receipt check."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, read, require


def summarize(root):
    results = decode(read(root/"results.json"))
    modes = decode(read(root/"campaign.json"))["modes"]
    require(len(modes) == 2 and modes[0] == "agent", "expected paired trial")
    a, b = modes
    pairs, totals = {}, {}
    unique = set()
    for mode in modes:
        arm = results["arms"][mode]
        path = root/(mode+".zip")
        require(digest(read(path)) == results["archives"][mode], "archive")
        successes = set()
        costs = dict(wall_ns=0, cpu_ns=0, grade_ns=0, system_calls=0, tools=0, input_tokens=0,
                     output_tokens=0, inference_ns=0, test_ns=0, intervention=0, changes=0)
        first, rescues, losses = [], [], []
        with ZipFile(path) as files:
            for key, record in sorted(arm.items()):
                steps = [decode(line) for line in files.read(key+"/runs/job/events.jsonl").splitlines()]
                outputs = [s["details"] for s in steps if s["event"] == "Inference"]
                issues = [o["node"] for o in outputs if o.get("response", {}).get("limit")]
                actions = [s["details"]["proposal"]["action"] for s in steps if s["event"] == "Route"]
                tools = [s["details"]["device"] for s in steps if s["event"] == "Tool"]
                usage = record["usage"]
                require(len(outputs) == usage["calls"] and len(tools) <= usage["tools"] and
                        (len(tools) == usage["tools"] or usage["status"] == "Blocked"), "meter")
                grades = record["grades"]
                for g in grades.values():
                    if g["votes"]:
                        unique.add((key, g["product"], tuple(g["votes"])))
                initial = grades.get("first", {})
                if initial.get("passed"):
                    first.append(key)
                    if not record["file"]:
                        losses.append(key)
                elif initial and record["file"]:
                    rescues.append(key)
                if record["file"]:
                    successes.add(key)
                pairs.setdefault(key, {})[mode] = dict(
                    initial=initial.get("passed"), final=bool(record["file"]), draft=initial.get("product"),
                    terminal=usage["reason"] or ("Delivered" if record["file"] else "independent rejection"),
                    capped=issues, routes=actions, no_observation=usage["tools"]-len(tools),
                    probes=tools.count("challenge/1"))
                costs["wall_ns"] += record["elapsed_ns"]
                costs["cpu_ns"] += record["cpu_ns"]
                costs["grade_ns"] += record["exam_ns"]
                costs["changes"] += usage["repairs"]
                costs["system_calls"] += usage["calls"]
                for name in ("tools", "input_tokens", "output_tokens", "inference_ns", "test_ns", "intervention"):
                    costs[name] += usage[name]
        totals[mode] = dict(n=len(arm), initial_pass=first, delivered=sorted(successes),
                            failed_initial_to_delivery=rescues, lost_after_initial_pass=losses,
                            delivered_per_hour=round(3600e9*len(successes)/costs["wall_ns"], 2), **costs)
    wins, losses = [], []
    for k, versions in pairs.items():
        x, y = versions[a], versions[b]
        versions["matched"] = x["draft"] is not None and x["draft"] == y["draft"]
        if x["final"] != y["final"]:
            (wins if y["final"] else losses).append(k)
    return dict(orders=pairs, totals=totals, trial_only=wins, control_only=losses,
                unique_opinion_pairs=len(unique), disagreements=sum(v[0] != v[1] for _, _, v in unique))


if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2, sort_keys=True))
