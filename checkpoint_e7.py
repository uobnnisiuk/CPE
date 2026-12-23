"""Private-only checkpoint comparison. No G3, QA acceptance or dispatch."""
from pathlib import Path
import argparse
import time

from cpe.generative import planning, plugins, workflow
from cpe.generative.equipment import Meter, LIMITS, diagnose
from cpe.generative.llama import PROFILE, Local
from cpe.generative.runtime import Inputs
from cpe.plant import Plant, Halt, Ledger, audit, decode, digest, encode, read, require, save_new, version
from direct_e5 import BenchGuard
from results_e7 import observations, delta


def checkpoint(folder, attachment):
    manifest = audit(folder)
    objective = decode(read(folder/"objective.json"))
    g1, g2 = (decode(read(folder/f"{key}.json")) for key in ("g1", "g2"))
    require(g1["parent"] == version(objective) and g2["g1"] == version(g1)
            and g1["inputs"]["order"] == digest(read(attachment)) and "delivery.zip" not in manifest
            and g2["route"] == "single" and g2["quality_loop"] == "e5"
            and objective["equipment"] == PROFILE and objective["limits"] == LIMITS, "checkpoint")
    spec, = planning.intake(decode(read(attachment)), g1["request"]).values()
    require([spec] == g1["functions"] and g2["steps"][spec["name"]]["attempts"] == 3, "contract")
    events = list(map(decode, read(folder/"events.jsonl").splitlines()))
    def records(kind):
        return [e["details"] for e in events if e["event"] == kind]

    calls, tests = records("Inference"), records("Tested")
    require(len(calls) == len(tests) == 3, "three trials")
    prev = None
    stages = []
    for i, (call, test) in enumerate(zip(calls, tests), 1):
        msg = call["message"]
        code = workflow.extract(msg["start"] + call["response"]["text"], "")
        require(call["seed"] == objective["seed"]+i-1 and call["state"] == "ok"
                and call["response"]["prompt"] == version(Local().prompt(msg))
                and test["target"] == version(workflow.join([code])) and test["cases"] == version([spec])
                and version(code) == records("Generated")[i-1]["output"], "source")
        result = diagnose(code, [spec])
        require({k: v for k, v in result.items() if k != "cells"} == test["result"], "reinspection")
        prev, decision = workflow.assess(result, [spec], code, prev, i, 3, {})
        require(records("Assessment")[i-1] == dict(observation=prev, decision=decision), "diagnostic")
        stages.append((code, result))
    spent = dict(calls=2, tools=2, repairs=1,
                 input_tokens=sum(c["response"]["input"] for c in calls[:2]),
                 output_tokens=sum(c["response"]["output"] for c in calls[:2]))
    seconds = LIMITS["seconds"] - sum(x["elapsed_ns"] for x in calls[:2] + tests[:2])/1e9
    require(seconds >= 50, "reserve")
    return objective["seed"], g1["request"], spec, stages[:2], spent, calls[-1]["message"]


def run(plant, attachment, model, name, choice, original):
    seed, request, spec, stages, spent, reference = original
    before, result = stages[-1]
    db = Ledger(plant, name)
    guard = BenchGuard(db, Inputs(attachment))
    guard.calls = 4
    meter = Meter(guard, model, seed, "e5", True)
    meter.totals.update(spent)
    start = time.monotonic_ns()
    guard.deadline = time.monotonic()+50
    db.send("data", "L4", "L3", "PluginSet", record=plugins.ready(choice))
    episode = workflow.Episode(choice)
    for i, (source, observed) in enumerate(stages, 1):
        obs, decision = episode.observe(observed, [spec], source, i, 3, {})
        db.send("observation", "L1", "L1", "Assessment", observation=obs, decision=decision)
    require(decision["action"] in ("boundary", "retain"), "unauthorized continuation")
    feedback = episode.repair(result, before, "", spec)
    message = episode.message(request, spec, "", feedback)
    if name == "standard":
        require(message == reference, "baseline context")
    save_new(db.path/"checkpoint.json", encode(dict(source=before, test=result, spent=spent)))
    db.send("control", "L1", "L1", "Repair", **feedback["command"])

    def once():
        response = meter.complete("L1", spec["name"], message, 520)
        code, edit = workflow.candidate_text(message, response, "", "bound-v2", feedback)
        require(len(code.encode()) <= 24000 and "<|" not in code, "action")
        save_new(db.path/"attempt.py", code.encode())
        return meter.test(spec["name"], workflow.join([code]), [spec]), edit

    try:
        verdict, edit = plugins.trials(choice, 1, once)
    except Halt as exc:
        verdict, edit = dict(verdict="Inconclusive", errors=[str(exc)], checked=0), "none"
    guard.check()
    stats = dict(mode=name, outcome=verdict["verdict"], edit=edit,
                 elapsed_ns=time.monotonic_ns()-start,
                 **delta(observations(result, spec), observations(verdict, spec)),
                 **{k: v-spent.get(k, 0) for k, v in meter.totals.items() if type(v) is int})
    ref = db.put("L3", "summary", stats)
    db.put("L4", "decision", dict(summary=ref, next="MeasureOnly"))
    db.seal()
    audit(db.path)
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("run", "attachment", "out"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    original = checkpoint(args.run, args.attachment)
    args.out.mkdir()
    plant = Plant(args.out)
    modes = {"standard": plugins.Selection(), "field": plugins.Selection(optimizer="field"),
             "edit": plugins.Selection(harness="aider")}
    with Local() as model:
        for key, choice in modes.items():
            print(run(plant, args.attachment, model, key, choice, original), flush=True)
