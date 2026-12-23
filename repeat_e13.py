"""Reorder only the changed dispositions, without exposing grades to the model."""
import os
from pathlib import Path
import sys

from cpe.plant import audit, decode, read, require
from line_e9 import offline, run
from line_e11 import sources


def different(left, right):
    def status(root, key):
        path = root/"runs"/key
        audit(path)
        return decode(read(path/"summary.json"))["status"]
    return [(key, path) for key, path in sources("screen")
            if status(left, key) != status(right, key)]


if __name__ == "__main__":
    sys.addaudithook(offline)
    require("CPE_QA_CONTRACT" not in os.environ, "use the worker CLI for extra QA")
    before, after, dest = map(Path, sys.argv[1:])
    orders = different(before, after)
    if orders:
        run(dest, "q40", orders, "clean")
