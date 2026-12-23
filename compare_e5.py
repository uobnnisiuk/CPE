"""Matched E4 tag vs E5 repair. Uses public orders and one local model only."""
import argparse
import importlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import time

from cpe import plant
from cpe.generative import runtime
from cpe.generative.equipment import LIMITS
from cpe.generative.llama import Local

BASE = "6955cfe720de43bcf1f094cef2137ac7f1c97db2"


def reference(root):
    commit = subprocess.check_output(["git", "rev-parse", "cpe-e4-v1^{commit}"]).decode().strip()
    plant.require(commit == BASE, "wrong E4 tag")
    data = subprocess.check_output(["git", "archive", commit, "cpe"])
    with tarfile.open(fileobj=io.BytesIO(data)) as z:
        z.extractall(root, filter="data")
    spec = importlib.util.spec_from_file_location("reference", root/"cpe/__init__.py")
    package = importlib.util.module_from_spec(spec)
    sys.modules["reference"] = package
    spec.loader.exec_module(package)
    ref = importlib.import_module("reference.generative.runtime")
    for name in ("llama.py", "planning.py"):
        plant.require((root/"cpe/generative"/name).read_bytes() == (plant.HERE/"generative"/name).read_bytes(),
                      "equipment or planning changed")
    plant.require(ref.LIMITS == LIMITS, "budget mismatch")
    return package.plant, ref


def orders(suite):
    if suite == "known":
        for i, (name, seed) in enumerate([("alpha", 71), ("delta", 193), ("foxtrot", 193)]):
            yield Path("examples/e4/main")/(name+".json"), seed, i%2
    else:
        tasks = sorted(Path("examples/e5/final").glob("*.json"))
        plant.require(len(tasks) == 4, "missing order")
        for rep, seed in enumerate((71, 193)):
            for i, path in enumerate(tasks):
                yield path, seed, (rep+i)%2


def compare(suite, out):
    out.mkdir()
    with TemporaryDirectory() as tmp, Local() as model:
        arms = {"e4": reference(Path(tmp)), "e5": (plant, runtime)}
        plants = {}
        for arm, (control, _) in arms.items():
            folder = out/arm
            plants[arm] = control.Plant(folder)
            plant.save_new(folder/"settings.json", plant.encode(dict(
                baseline=BASE, loop=arm, profile=model.profile, limits=LIMITS,
                suite=suite, startup_ns=model.startup_ns)))
        for path, seed, first in orders(suite):
            for arm in (("e4", "e5") if first == 0 else ("e5", "e4")):
                control, line = arms[arm]
                station = plants[arm]
                name = f"{arm}-{path.stem}-{seed}"
                options = {"loop": "e5"} if arm == "e5" else {}
                start = time.monotonic_ns()
                request = control.decode(control.read(path))["request"]
                stats = line.submit(station, name, request, path, model, seed, **options)
                elapsed = time.monotonic_ns()-start
                manifest = control.audit(station.lookup(name))
                row = dict(run=name, elapsed_ns=elapsed, delivery=manifest.get("delivery.zip"), **stats)
                with (out/arm/"timing.jsonl").open("a") as stream:
                    stream.write(json.dumps(row, sort_keys=True)+"\n")
                print(name, stats["status"], stats["calls"], stats["repairs"], round(elapsed/1e9, 2),
                      flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("suite", choices=("known", "final"))
    p.add_argument("out", type=Path)
    args = p.parse_args()
    compare(args.suite, args.out)
