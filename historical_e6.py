"""Read-only E6 retrospective. Read public records, never execute generated code.

Each cohort is separate. E4 post reruns main orders and E5 known reuses three.
Seconds are summed before rounding. Production means the first inference for
each module or function. Repair inference and its local tests are disjoint.
External grading is outside the measured order duration.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile


RECORDS = Path(__file__).resolve().parent / "records"
COHORTS = ("e4/main", "e4/post", "e5/known/e5", "e5/final/e5")
PHASES = ("plan", "production", "repair")


def digest(raw):
    return sha256(raw).hexdigest()


def version(value):
    return digest((json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode())


def check(condition, run, label):
    if not condition:
        raise ValueError(f"{run} {label}")


def graphs(files, row, events, stats):
    """Check the approved graph against G1, the model proposal and dispatch."""
    run = row["run"]
    if row["arm"] == "A":
        check("g2.json" not in files, run, "unexpected plan")
        return {}
    g1, g2, instance = (json.loads(files[key + ".json"]) for key in ("g1", "g2", "instance"))
    check(g1["inputs"]["order"] == row["attachment"] and
          g1["parent"] == digest(files["objective.json"]) and
          g2["g1"] == digest(files["g1.json"]) and
          instance["g2"] == digest(files["g2.json"]), run, "graph references")
    specs = {f["name"]: f for f in g1["functions"]}
    steps = g2["steps"]
    plan, = [e["details"] for e in events if e["event"] == "Inference" and e["to"] == "L3"]
    proposal = json.loads(plan["response"]["text"])
    check(proposal == g2["proposal"] and proposal["steps"].keys() == specs.keys() and
          steps.keys() == specs.keys() | {"qa"} and
          steps["qa"] == dict(role="QA", op="inspect-code", deps=list(specs)), run, "plan")
    check([e["details"]["plan"] for e in events if e["event"] == "dispatch"] ==
          [digest(files["g2.json"])], run, "dispatch")
    stats.update(plans=1, production_steps=len(specs), qa_steps=1, qa_edges=len(steps["qa"]["deps"]))
    for node, spec in specs.items():
        step, proposed = steps[node], proposal["steps"][node]
        check(step["role"] == "L1" and step["op"] == "generate" and
              step["contract"] == version(spec) and step["deps"] == spec["uses"] and
              proposed["needs"] == (",".join(spec["uses"]) or "(input)") and
              all(step[k] == proposed[k] for k in ("attempts", "approach")), run, node)
        stats["production_edges"] += len(step["deps"])
        stats[f'limit_{step["attempts"]}_steps'] += 1
        schema = plan["message"]["schema"]["properties"]["steps"]["properties"][node]
        stats["single_choice_needs"] += len(schema["properties"]["needs"]["enum"]) == 1
    work = [e["details"]["node"] for e in events if e["event"] == "work"]
    check(work == g2["schedule"][:len(work)] and
          set(work) == instance["nodes"].keys() - {"qa"}, run, "work order")
    stats["started_steps"] += len(work)
    stats["unstarted_steps"] += len(specs) - len(work)
    return steps


def measure(files, row, score):
    run = row["run"]
    manifest = files.pop("manifest.json")
    check(digest(manifest) == score["manifest"] and
          json.loads(manifest) == {k: digest(v) for k, v in files.items()}, run, "manifest")
    events = list(map(json.loads, files["events.jsonl"].splitlines()))
    check(all(e["run"] == run and e["seq"] == i for i, e in enumerate(events, 1)), run, "sequence")
    stats = Counter(orders=1, accepted=score["accepted"], first_accepted=score["first"],
                    elapsed_ns=row["elapsed_ns"], grading_ns=score["elapsed_ns"],
                    repaired_orders=bool(row["repairs"]),
                    accepted_after_repair=bool(row["repairs"]) and score["accepted"])
    steps = graphs(files, row, events, stats)
    lineage, outputs = {}, {}
    for e in events:
        d, event = e["details"], e["event"]
        node = d.get("node")
        if event == "work":
            step = steps[node]
            check(set(step["deps"]) <= lineage.keys() and d["limit"] == step["attempts"],
                  run, "prerequisites")
            stats["started_edges"] += len(step["deps"])
        elif event == "Repair":
            check(d["previous"] == outputs[node], run, "prior output")
            # These frozen graphs have at most one parent, always a root.
            parents = steps[node]["deps"] if steps else []
            prefix = lineage[parents[0]]["output"] if parents else version("")
            check(len(parents) <= 1 and d["reuse"] == prefix, run, "parent reuse")
            stats["reused_parents"] += len(parents)
        elif event == "Inference":
            check(d["state"] == "ok", run, "inference")
            phase = "plan" if node == "plan" else "repair" if node in outputs else "production"
            if steps and phase != "plan":
                hint = "Planning suggestion (check against specification): " + steps[node]["approach"]
                stats[phase + "_with_hint"] += hint in d["message"]["text"]
            stats[phase + "_calls"] += 1
            stats[phase + "_ns"] += d["elapsed_ns"]
            stats[phase + "_input_tokens"] += d["count"]
            stats[phase + "_output_tokens"] += d["response"]["output"]
            number = d["number"]
        elif event == "Generated":
            stats["identical_repairs"] += outputs.get(node) == d["output"]
            outputs[node] = d["output"]
        elif event == "Tested":
            kind = "qa" if e["to"] == "QA" else phase
            stats[kind + "_tests"] += 1
            stats[kind + "_test_ns"] += d["elapsed_ns"]
            stats["test_ns"] += d["elapsed_ns"]
        elif event == "StageAccepted":
            check(d["target"] == outputs[node], run, "stage output")
            lineage[node] = dict(output=d["target"], call=number,
                                 parents={p: lineage[p]["output"] for p in steps[node]["deps"]})
            stats["accepted_steps"] += 1
    if steps:
        check(("g3.json" in files) == score["delivered"], run, "delivery")
        if "g3.json" in files:
            g3 = json.loads(files["g3.json"])
            check(g3["g2"] == digest(files["g2.json"]) and g3["lineage"] == lineage and
                  lineage.keys() == steps.keys() - {"qa"}, run, "G3 lineage")
            stats["g3"] += 1
            stats["g3_edges"] += sum(len(x["parents"]) for x in lineage.values())
    for field in ("calls", "input_tokens", "output_tokens"):
        stats[field] = sum(stats[p + "_" + field] for p in PHASES)
    stats["inference_ns"] = sum(stats[p + "_ns"] for p in PHASES)
    stats["other_ns"] = stats["elapsed_ns"] - stats["inference_ns"] - stats["test_ns"]
    check(stats["other_ns"] >= 0 and all(stats[k] == row[k] for k in
          ("calls", "input_tokens", "output_tokens", "plan_calls", "inference_ns", "test_ns"))
          and stats["repair_calls"] == row["repairs"] and stats["reused_parents"] == row["reused"],
          run, "metering")
    return stats


def summarize(stats):
    for key in ("plans production_steps production_edges qa_steps qa_edges single_choice_needs "
                "limit_2_steps limit_3_steps started_steps unstarted_steps started_edges "
                "accepted_steps g3 g3_edges reused_parents production_with_hint repair_with_hint "
                "qa_tests qa_test_ns").split():
        stats.setdefault(key, 0)
    for phase in PHASES:
        stats[phase + "_tokens"] = stats[phase + "_input_tokens"] + stats[phase + "_output_tokens"]
        for suffix in ("_ns", "_calls", "_input_tokens", "_output_tokens"):
            stats.setdefault(phase + suffix, 0)
    stats["tokens"] = stats["input_tokens"] + stats["output_tokens"]
    stats["repair_including_tests_ns"] = stats["repair_ns"] + stats["repair_test_ns"]
    for key in ("elapsed_ns", "inference_ns", "tokens", "calls"):
        unit = key.removesuffix("_ns")
        numerator = stats["plan_ns" if key.endswith("_ns") else "plan_" + key]
        stats["plan_fraction_" + unit] = round(numerator / stats[key], 6)
    return {key[:-3] + "_s" if key.endswith("_ns") else key:
            round(value / 1e9, 6) if key.endswith("_ns") else value for key, value in stats.items()}


def main():
    result = {}
    for path in COHORTS:
        base = RECORDS / path
        scores = json.loads((base / "scores.json").read_bytes())
        rows = list(map(json.loads, (base / "timing.jsonl").read_bytes().splitlines()))
        check(len(rows) == len(scores) and {r["run"] for r in rows} == scores.keys(), path, "runs")
        with ZipFile(base / "ledgers.zip") as archive:
            for row in rows:
                run = row["run"]
                files = {name.split("/")[1]: archive.read(name) for name in archive.namelist()
                         if name.startswith(run + "/")}
                cohort = path + "/" + row["arm"] if path.startswith("e4/") else path
                result.setdefault(cohort, Counter()).update(measure(files, row, scores[run]))
    print(json.dumps({key: summarize(val) for key, val in result.items()}, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
