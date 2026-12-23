"""Known E6 regression, separate from the new-task comparisons."""
from pathlib import Path
import subprocess
import sys
import time

from compare_e7 import CONFIG
from cpe.generative.llama import Local
from cpe.generative.runtime import submit
from cpe.generative.verify import verify
from cpe.plant import Plant, decode, encode, read, save_new

# The known repair case exercised bound-v2, revise, sibling retention and a fan-in in E6.
SOURCE = Path("examples/e6/external/quartz.json")
MODES = ("serial", "field", "edit", "networkx")


def run(dest):
    dest.mkdir()
    plant = Plant(dest)
    outcomes = {}
    rev = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
    subprocess.run(["git", "diff", "--exit-code", rev, "--", "cpe", "release_e7.py"], check=True)
    with Local() as model:
        for key in MODES:
            name = "release-"+key
            start = time.monotonic_ns()
            request = decode(read(SOURCE))["request"]
            stats = submit(plant, name, request, SOURCE, model, 71, route="partition",
                           selection=CONFIG[key][1])
            elapsed = time.monotonic_ns()-start
            verified = None
            if stats["status"] == "Delivered":
                verified = verify(plant.lookup(name), SOURCE, request)
            outcomes[name] = dict(summary=stats, verified=verified, elapsed_ns=elapsed)
            print(name, stats["status"], stats["calls"], stats["repairs"], flush=True)
    save_new(dest/"release.json", encode(dict(source=rev, outcomes=outcomes)))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
