"""Paired L1 intervention. Same approved controls, only the signature and echo handling in L1 change."""
import argparse
import json
from pathlib import Path
import time

from cpe.generative.equipment import LIMITS
from cpe.generative.llama import Local
from cpe.generative.runtime import submit
from cpe.plant import Plant, audit, decode, encode, read, save_new

POLICIES = ["prefix-v1", "bound-v2"]


def study(out, suite):
    out.mkdir()
    tasks = sorted(Path("examples/e4/holdout").glob("*.json")) if suite == "holdout" else [
        Path("examples/e4/main/delta.json")]
    seeds = [71, 193] if suite == "holdout" else [71]
    plants = {}
    with Local() as model:
        for policy in POLICIES:
            target = out/policy
            target.mkdir()
            plants[policy] = Plant(target/"plant")
            save_new(target/"settings.json", encode(dict(
                profile=model.profile, limits=LIMITS, suite=suite,
                normalization=policy, startup_ns=model.startup_ns)))
        for rep, seed in enumerate(seeds):
            for i, path in enumerate(tasks):
                order = POLICIES if (rep+i)%2 == 0 else POLICIES[::-1]
                for policy in order:
                    name = f"b-{path.stem}-{seed}"
                    plant = plants[policy]
                    start = time.monotonic_ns()
                    request = decode(read(path))["request"]
                    stats = submit(plant, name, request, path, model, seed, normalization=policy, loop="e4")
                    elapsed = time.monotonic_ns()-start
                    manifest = audit(plant.lookup(name))
                    row = dict(run=name, elapsed_ns=elapsed, delivery=manifest.get("delivery.zip"),
                               **stats)
                    with (out/policy/"timing.jsonl").open("a") as stream:
                        stream.write(json.dumps(row, sort_keys=True)+"\n")
                    print(name, policy, stats["status"], stats["calls"], stats["repairs"],
                          round(elapsed/1e9, 2), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("directory", type=Path)
    ap.add_argument("suite", choices=("discovery", "holdout"))
    a = ap.parse_args()
    study(a.directory, a.suite)
