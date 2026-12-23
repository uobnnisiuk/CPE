"""Separate E7 difficulty check, without hidden data."""
import sys
import time
from pathlib import Path

from cpe.generative.llama import Local
from cpe.generative.runtime import submit
from cpe.plant import Plant, decode, encode, read, save_new

SAMPLES = ("e6/pilot", "e8/moss", "e7/external/violet")


def run(out):
    out.mkdir()
    store = Plant(out)
    rows = {}
    with Local() as model:
        for path in SAMPLES:
            src = Path("examples/"+path+".json")
            start = time.monotonic_ns()
            row = submit(store, "pilot-"+src.stem, decode(read(src))["request"], src, model)
            rows[path] = dict(row, elapsed_ns=time.monotonic_ns()-start)
            print(path, row["status"], row["calls"], flush=True)
    save_new(out/"pilot.json", encode(rows))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
