"""Independent DSPy bench. Borrow XRI, isolated inspection and public contracts only."""
from pathlib import Path
import sys
import time

from cpe.generative import planning, rollouts, workflow
from cpe.generative.equipment import Meter, LIMITS, passes
from cpe.generative.llama import Local
from cpe.generative.runtime import Inputs
from cpe.plant import Guard, Ledger, Plant, audit, decode, encode, read, require, save_new, version


def score(test, spec):
    if passes(test, [spec]):
        return 1.0
    require(test["verdict"] == "Fail" and test["errors"], "no verdict")
    if any("modified input arguments" in row[1] for row in test.get("failures", [])):
        return 0.0
    total = sum(len(t["expected"]) for t in spec["tests"])
    return sum(item["pass"] for item in test.get("cells", []))/(total+1)


def bench(store, model, src, name, seed=71):
    start = time.monotonic_ns()
    db = Ledger(store, name)
    guard = Guard(db, Inputs(src))
    guard.deadline = start/1e9+LIMITS["seconds"]
    meter = Meter(guard, model, seed, "e5", True)
    order = decode(guard.pins.raw["order"])
    request = order["request"]
    spec, = planning.intake(order, request).values()
    msg = workflow.context(request, [spec], "", "", None, "bound-v2")
    codes = []

    def generate(index, temperature):
        return meter.complete("L1", spec["name"], dict(msg, temperature=temperature), 520)

    def inspect(index, response):
        code = workflow.extract(msg["start"]+response, "")
        require(len(code.encode()) <= 24000 and "<|" not in code, "action")
        codes.append(code)
        save_new(db.path/f"trial-{index+1}.py", code.encode())
        test = meter.test(spec["name"], code, [spec])
        return score(test, spec)

    winner, rewards = rollouts.best(msg["text"], [None]*3, generate, inspect)
    db.send("observation", "L1", "L1", "Selection", winner=winner+1, rewards=rewards,
            output=version(codes[winner]))
    guard.check()
    stats = dict(task=src.stem, attachment=guard.pins.hashes["order"], seed=seed,
                 winner=winner+1, rewards=rewards, profile=model.profile, **meter.totals)
    ref = db.put("L3", "summary", stats)
    db.put("L4", "decision", dict(summary=ref, next="MeasureOnly"))
    db.seal()
    audit(db.path)
    return dict(stats, elapsed_ns=time.monotonic_ns()-start)


def main(out):
    out.mkdir()
    store = Plant(out)
    data = {}
    with Local() as model:
        for src in (Path("examples/e8/moss.json"), Path("examples/e7/external/violet.json")):
            row = bench(store, model, src, "original-"+src.stem)
            print(src.stem, row["winner"], row["rewards"], flush=True)
            data[src.stem] = row
    save_new(out/"bench.json", encode(data))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
