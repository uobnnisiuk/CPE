"""Pre-registered single-slot experiment. This entry point has no access to grading inputs."""
import json
from pathlib import Path
import subprocess
import sys
import time

from bench_e8 import bench
from cpe.generative import plugins, rollouts, runtime
from cpe.generative.equipment import LIMITS
from cpe.generative.llama import Local
from cpe.generative.verify import verify
from cpe.plant import Plant, audit, decode, encode, read, require, save_new

ARMS = ("standard", "external", "integrated")
TASKS = ("acorn", "birch", "cedar", "drift")
MODE = "sample"
PUBLIC = Path("examples/e8/final")


def offline(event, args):
    if event in ("socket.connect", "socket.bind"):
        require(args[1][0] == "127.0.0.1", "nonlocal endpoint")
    if event == "socket.getaddrinfo":
        require(args[0] == "127.0.0.1", "nonlocal lookup")


def produce(store, model, arm, task):
    name = arm+"-"+task
    src = PUBLIC/(task+".json")
    if arm == "external":
        return bench(store, model, src, name, MODE)
    choice = plugins.Selection(optimizer=MODE) if arm == "integrated" else plugins.Selection()
    return runtime.submit(store, name, decode(read(src))["request"], src, model,
                          route="single", selection=choice)


def run(out):
    source = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
    subprocess.run(["git", "diff", "--exit-code", source, "--", "cpe", str(PUBLIC),
                    "bench_e8.py", "compare_e8.py"], check=True)
    out.mkdir()
    stations = {a: Plant(out/a) for a in ARMS}
    sys.addaudithook(offline)
    start = time.monotonic_ns()
    rollouts.load()
    load_ns = time.monotonic_ns()-start
    with Local() as model:
        settings = dict(source=source, optimizer=MODE, profile=model.profile, limits=LIMITS,
                        seed=71, startup_ns=model.startup_ns, load_ns=load_ns)
        save_new(out/"settings.json", encode(settings))
        for i, task in enumerate(TASKS):
            j = i % len(ARMS)
            for arm in ARMS[j:]+ARMS[:j]:
                name = arm+"-"+task
                start = time.monotonic_ns()
                row = produce(stations[arm], model, arm, task)
                elapsed = time.monotonic_ns()-start
                path = stations[arm].lookup(name)
                audit(path)
                if arm != "external" and row["status"] == "Delivered":
                    src = PUBLIC/(task+".json")
                    verify(path, src, decode(read(src))["request"])
                with (out/arm/"timing.jsonl").open("a") as stream:
                    stream.write(json.dumps(dict(run=name, elapsed_ns=elapsed))+"\n")
                print(name, row["status"], row["calls"], round(elapsed/1e9, 2), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
