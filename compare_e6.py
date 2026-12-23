"""Matched E5 and E6 designs. Uses public orders and one local model only."""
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

BASE = "b8c09f8b150ae766eae4470b54a19b80334b0940"


def reference(root):
    commit = subprocess.check_output(["git", "rev-parse", "cpe-e5-v1^{commit}"]).decode().strip()
    plant.require(commit == BASE, "wrong E5 tag")
    data = subprocess.check_output(["git", "archive", commit, "cpe"])
    with tarfile.open(fileobj=io.BytesIO(data)) as z:
        z.extractall(root, filter="data")
    spec = importlib.util.spec_from_file_location("reference", root/"cpe/__init__.py")
    package = importlib.util.module_from_spec(spec)
    sys.modules["reference"] = package
    spec.loader.exec_module(package)
    ref = importlib.import_module("reference.generative.runtime")
    for name in ("llama.py", "quality.py", "software.py"):
        plant.require((root/"cpe/generative"/name).read_bytes() == (plant.HERE/"generative"/name).read_bytes(),
                      "equipment or repair changed")
    plant.require(ref.LIMITS == LIMITS, "budget mismatch")
    return package.plant, ref


def orders(suite):
    if suite == "known":
        for i, (name, seed) in enumerate([("alpha", 71), ("delta", 193), ("foxtrot", 193)]):
            yield Path("examples/e4/main")/(name+".json"), seed, i%2
    else:
        tasks = sorted((Path("examples/e6")/suite).glob("*.json"))
        plant.require(len(tasks) == 3, "missing order")
        for rep, seed in enumerate((71, 193)):
            for i, path in enumerate(tasks):
                yield path, seed, (rep+i)%2


class ReferenceModel:
    """Translate the local adapter's interlock to the frozen package's exception type."""
    def __init__(self, model, control):
        self.model = model
        self.profile = model.profile
        self.halt = control.Halt

    def translate(self, method, *args):
        try:
            return method(*args)
        except plant.Halt as exc:
            raise self.halt(str(exc), exc.status) from exc

    def generate(self, *args):
        return self.translate(self.model.generate, *args)

    def count(self, *args):
        return self.translate(self.model.count, *args)


def timed_submit(line, station, name, path, model, seed, arm):
    original = line.planning.design
    plan_ns = 0

    def measure(*args, **kw):
        nonlocal plan_ns
        start = time.monotonic_ns()
        try:
            return original(*args, **kw)
        finally:
            plan_ns += time.monotonic_ns()-start

    options = {} if arm == "e5" else {"route": arm}
    line.planning.design = measure
    try:
        start = time.monotonic_ns()
        request = plant.decode(plant.read(path))["request"]
        stats = line.submit(station, name, request, path, model, seed, **options)
        elapsed = time.monotonic_ns()-start
        return dict(elapsed_ns=elapsed, plan_ns=plan_ns, **stats)
    finally:
        line.planning.design = original


def compare(suite, out):
    source = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
    subprocess.run(["git", "diff", "--exit-code", source, "--", "cpe", "examples/e6",
                    "compare_e6.py"], check=True)
    out.mkdir()
    with TemporaryDirectory() as tmp, Local() as model:
        arms = {arm: (plant, runtime) for arm in ("single", "partition")} if suite == "external" else {
            "e5": reference(Path(tmp)), "compiled": (plant, runtime)}
        plants = {}
        for arm, (control, _) in arms.items():
            folder = out/arm
            plants[arm] = control.Plant(folder)
            plant.save_new(folder/"settings.json", plant.encode(dict(
                source=BASE if arm == "e5" else source, baseline=BASE, route=arm, profile=model.profile,
                limits=LIMITS, suite=suite, startup_ns=model.startup_ns)))
        for path, seed, first in orders(suite):
            for arm in (reversed(arms) if first else arms):
                control, line = arms[arm]
                station = plants[arm]
                name = f"{arm}-{path.stem}-{seed}"
                adapter = ReferenceModel(model, control) if arm == "e5" else model
                stats = timed_submit(line, station, name, path, adapter, seed, arm)
                manifest = control.audit(station.lookup(name))
                row = dict(run=name, delivery=manifest.get("delivery.zip"), **stats)
                with (out/arm/"timing.jsonl").open("a") as stream:
                    stream.write(json.dumps(row, sort_keys=True)+"\n")
                print(name, stats["status"], stats["calls"], stats["repairs"],
                      round(stats["elapsed_ns"]/1e9, 2), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("suite", choices=("known", "specified", "external"))
    p.add_argument("out", type=Path)
    args = p.parse_args()
    compare(args.suite, args.out)
