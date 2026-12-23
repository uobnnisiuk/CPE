"""One isolated CPU slot and the normal CPE production path. No grading inputs."""
import json
from pathlib import Path
import subprocess
import sys
import time

from compare_e8 import offline
from cpe.generative import plugins, runtime
from cpe.generative.llama import Local
from cpe.generative.verify import verify
from cpe.plant import Plant, audit, decode, encode, read, require, save_new

KNOWN = ("tango", "umber", "violet", "willow")
FINAL = ("east", "fleet", "grove", "harbor", "ivory", "jetty")
PUBLIC = Path("examples/e7/external")
NEW = Path("examples/e9/final")


def run(dest, station, sources, harness="whole", seed=71):
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
    subprocess.run(["git", "diff", "--exit-code", revision, "--", "cpe", "line_e9.py"], check=True)
    dest.mkdir()
    store = Plant(dest)
    choice = plugins.Selection(harness=harness)
    with Local(station) as model:
        meta = dict(revision=revision, station=station, profile=model.profile,
                    startup_ns=model.startup_ns, harness=harness, seed=seed)
        save_new(dest/"installation.json", encode(meta))
        for name, source in sources:
            start = time.monotonic_ns()
            query = decode(read(source))["request"]
            row = runtime.submit(store, name, query, source, model, seed, selection=choice)
            duration = time.monotonic_ns()-start
            path = store.lookup(name)
            audit(path)
            if row["status"] == "Delivered":
                verify(path, source, query)
            with (dest/"time.jsonl").open("a") as stream:
                stream.write(json.dumps(dict(run=name, duration_ns=duration))+"\n")
            print(station, harness, name, row["status"], row["reason"], row["calls"],
                  row["input_tokens"], row["output_tokens"], round(duration/1e9, 3), flush=True)


if __name__ == "__main__":
    sys.addaudithook(offline)
    dest, station, harness, group = sys.argv[1:]
    require(group in ("known", "new"), "unknown group")
    root, tasks = (PUBLIC, KNOWN) if group == "known" else (NEW, FINAL)
    run(Path(dest), station, [(t, root/(t+".json")) for t in tasks], harness)
