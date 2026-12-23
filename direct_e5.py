"""One actual repair from each saved, naturally failing E4 checkpoint. No delivery."""
import argparse
import json
from pathlib import Path
import time

from audit_e4 import audit as audit_trial, ledgers
from cpe.generative import quality, software, workflow
from cpe.generative.equipment import Meter, LIMITS, inspect
from cpe.generative.llama import Local
from cpe.generative.runtime import Inputs
from cpe.plant import Plant, Guard, Ledger, Halt, audit, decode, digest, encode, read, require, save_new, version

MODES = ("e4", "nohint", "e5")


class BenchGuard(Guard):
    """Only one extra inference reservation per checkpoint, even on a transport fault."""
    sampled = False

    def _reserve(self, actor, op):
        if op == "generate":
            require(not self.sampled, "one repair reservation")
            self.sampled = True
        super()._reserve(actor, op)


def checkpoints():
    for group, suite in [("post", "main"), ("holdout/bound-v2", "holdout")]:
        source = Path("records/e4")/group
        audit_trial(source)
        timings = {r["run"]: r for r in map(json.loads, (source/"timing.jsonl").read_bytes().splitlines())}
        for run, files in sorted(ledgers(source).items()):
            events = list(map(json.loads, files["events.jsonl"].splitlines()))
            if not any(e["event"] == "Repair" for e in events):
                continue
            def parts(key):
                return [e["details"] for e in events if e["event"] == key]
            row = timings[run]
            path = Path("examples/e4")/suite/(row["task"]+".json")
            source_order = decode(read(path))
            calls = parts("Inference")
            plan = decode(files["g2.json"])
            initial = calls[1]
            node = initial["node"]
            step = plan["steps"][node]
            spec = next(f for f in source_order["functions"] if f["name"] == node)
            require(plan["normalization"] == "bound-v2" and step["attempts"] == 2 and not spec["uses"]
                    and calls[0]["node"] == "plan" and len(calls) == 3, "unexpected checkpoint")
            code = workflow.extract(initial["message"]["start"] + initial["response"]["text"], "")
            result = parts("Tested")[0]["result"]
            require(version(code) == parts("Generated")[0]["output"] and result["verdict"] == "Fail"
                    and inspect(code, [spec]) == result, "checkpoint mismatch")
            # The exact failure timestamp was not recorded. Even the entire original
            # order left at least 50 seconds, so reserve only 50 for all three arms.
            require(row["elapsed_ns"] < 50e9, "insufficient residual time")
            consumed = dict(calls=2, plan_calls=1, tools=1,
                            input_tokens=sum(u["count"] for u in calls[:2]),
                            output_tokens=sum(u["response"]["output"] for u in calls[:2]))
            case = dict(task=row["task"], node=node, suite=suite, attachment=digest(read(path)),
                        original=run, seed=row["seed"], g2=version(plan), hint=step["approach"],
                        initial=version(code), test=result, ledger=digest(files["manifest.json"]),
                        spent=consumed, seconds=50, attempts=1, original_message=version(calls[2]["message"]))
            yield path, source_order["request"], spec, code, case


def run_one(plant, model, mode, checkpoint):
    path, request, spec, code, case = checkpoint
    name = mode+"-"+case["original"]
    db = Ledger(plant, name)
    guard = BenchGuard(db, Inputs(path))
    meter = Meter(guard, model, case["seed"])
    meter.totals.update(case["spent"])
    save_new(db.path/"case.json", encode(case))
    save_new(db.path/"initial.py", code.encode())
    start = time.monotonic_ns()
    guard.deadline = time.monotonic()+case["seconds"]
    result = case["test"]
    strategy = mode
    if mode == "e5":
        seen = software.observe(result, [spec], code)
        decision = quality.decide(seen, None, 1, 2, {})
        strategy = decision["action"]
        db.send("observation", "L1", "L1", "Assessment", observation=seen, decision=decision)
        msg = software.revision(request, spec, "", seen, strategy, workflow.RULES)
    else:
        hint = case["hint"] if mode == "e4" else ""
        msg = workflow.context(request, [spec], "", hint,
                               dict(source=code, errors=result["errors"][:4]), "bound-v2")
        if mode == "e4":
            require(version(msg) == case["original_message"], "not E4 feedback")
    db.send("control", "L1", "L1", "Repair", mode=mode, strategy=strategy,
            target=case["initial"], defects=result["errors"])
    state = "Blocked"
    try:
        # A failed transport must not consume an additional experimental inference.
        response = meter.complete("L1", case["node"], msg, 520)
        require(meter.totals["calls"] == 3, "unexpected equipment retry")
        new = workflow.extract(msg["start"]+response, "")
        require(len(new.encode()) <= 24000 and "<|" not in new, "invalid action")
        save_new(db.path/"revised.py", new.encode())
        state = meter.test(case["node"], new, [spec])["verdict"]
    except Halt as exc:
        state = exc.status
    guard.check()
    stats = dict(mode=mode, strategy=strategy, local=state, elapsed_ns=time.monotonic_ns()-start,
                 **{k: v-case["spent"].get(k, 0) for k, v in meter.totals.items() if type(v) is int})
    ref = db.put("L3", "summary", stats)
    db.put("L4", "decision", dict(summary=ref, next="MeasureOnly"))
    db.seal()
    audit(db.path)
    print(name, state, round(stats["elapsed_ns"]/1e9, 2), flush=True)


def main(out):
    cases = list(checkpoints())
    require(len(cases) == 10, "incomplete corpus")
    out.mkdir()
    plant = Plant(out)
    with Local() as model, plant.lock("worker", False):
        save_new(out/"settings.json", encode(dict(profile=model.profile, limits=LIMITS,
                                                  startup_ns=model.startup_ns, suite="direct")))
        for i, checkpoint in enumerate(cases):
            offset = i % len(MODES)
            for mode in MODES[offset:]+MODES[:offset]:
                run_one(plant, model, mode, checkpoint)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    main(parser.parse_args().out)
