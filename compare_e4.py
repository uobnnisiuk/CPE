"""Run sealed paired trials using public inputs only. No scoring code here."""
import argparse
import json
from pathlib import Path
import time

from cpe.generative.equipment import LIMITS
from cpe.generative.llama import Local
from cpe.generative.runtime import submit
from cpe.plant import Plant, audit, decode, encode, read, save_new


def benchmark(out, suite):
    public = Path("examples/e4")/("main" if suite == "post" else suite)
    tasks = sorted(public.glob("*.json"))
    if len(tasks) != {"main": 6, "holdout": 3, "post": 6}[suite]:
        raise ValueError("suite")
    out.mkdir()
    plant = Plant(out/"plant")
    with Local() as model:
        extra = {"normalization": "bound-v2"} if suite == "post" else {}
        save_new(out/"settings.json", encode(dict(limits=LIMITS, profile=model.profile,
                                                  startup_ns=model.startup_ns, suite=suite, **extra)))
        for rep, seed in enumerate((71, 193)):
            for i, path in enumerate(tasks):
                for arm in ("AB" if (rep+i)%2 == 0 else "BA"):
                    if suite == "post" and arm != "B":
                        continue
                    name = f"{arm.lower()}-{path.stem}-{seed}"
                    start = time.monotonic_ns()
                    request = decode(read(path))["request"]
                    stats = submit(plant, name, request, path, model, seed, arm=arm, loop="e4")
                    elapsed = time.monotonic_ns()-start
                    manifest = audit(plant.lookup(name))
                    row = dict(run=name, elapsed_ns=elapsed, delivery=manifest.get("delivery.zip"),
                               **stats)
                    with (out/"timing.jsonl").open("a") as stream:
                        stream.write(json.dumps(row, sort_keys=True)+"\n")
                    print(name, stats["status"], stats["calls"], stats["repairs"],
                          round(elapsed/1e9, 2), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("directory", type=Path)
    ap.add_argument("suite", choices=("main", "holdout", "post"))
    a = ap.parse_args()
    benchmark(a.directory, a.suite)
