"""One changed slot per comparison. No held tests or extra inference."""
from pathlib import Path
import json
import subprocess
import sys
import time

from cpe import plant
from cpe.generative import runtime
from cpe.generative.equipment import LIMITS
from cpe.generative.llama import Local
from cpe.generative.plugins import Selection, manifest


BASE = "e2332cf5a86ba25c690773b8759794ce37ced69e"
CONFIG = {
    "standard": ("single", Selection()),
    "field": ("single", Selection(optimizer="field")),
    "edit": ("single", Selection(harness="aider")),
    "serial": ("partition", Selection()),
    "networkx": ("partition", Selection(graph="networkx")),
}


def timed_submit(station, name, path, model, route, selection):
    design = runtime.planning.design
    ns = 0

    def measure(*args):
        nonlocal ns
        start = time.monotonic_ns()
        try:
            return design(*args)
        finally:
            ns += time.monotonic_ns()-start

    runtime.planning.design = measure
    try:
        start = time.monotonic_ns()
        request = plant.decode(plant.read(path))["request"]
        stats = runtime.submit(station, name, request, path, model, 71, route=route, selection=selection)
        elapsed = time.monotonic_ns()-start
        return dict(elapsed_ns=elapsed, plan_ns=ns, **stats)
    finally:
        runtime.planning.design = design


def run(out):
    source = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
    subprocess.run(["git", "diff", "--exit-code", source, "--", "cpe", "examples/e7",
                    "compare_e7.py"], check=True)
    out.mkdir()
    with Local() as model:
        stations = {}
        for arm, (route, selection) in CONFIG.items():
            dest = out/arm
            stations[arm] = plant.Plant(dest)
            settings = dict(source=source, baseline=BASE, arm=arm, suite="external",
                            route=route, plugins=manifest(selection), profile=model.profile,
                            limits=LIMITS, startup_ns=model.startup_ns)
            plant.save_new(dest/"settings.json", plant.encode(settings))
        for sequence in (["standard", "field", "edit"], ["serial", "networkx"]):
            for i, task in enumerate(("tango", "umber", "violet", "willow")):
                path = Path("examples/e7/external")/(task+".json")
                split = i % len(sequence)
                for arm in sequence[split:] + sequence[:split]:
                    name = f"{arm}-{task}-71"
                    stats = timed_submit(stations[arm], name, path, model, *CONFIG[arm])
                    files = plant.audit(stations[arm].lookup(name))
                    row = dict(run=name, delivery=files.get("delivery.zip"), **stats)
                    with (out/arm/"timing.jsonl").open("a") as stream:
                        stream.write(json.dumps(row, sort_keys=True)+"\n")
                    print(name, stats["status"], stats["calls"], stats["repairs"],
                          round(stats["elapsed_ns"]/1e9, 2), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
