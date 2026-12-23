"""Bounded production only. Use separate processes for independent marking."""
from pathlib import Path
import os
import sys

from cpe.plant import require
from line_e9 import offline, run
from line_e10 import FINAL as SCREEN

FINAL = ("basket", "museum", "radio", "studio")


def sources(group):
    require(group in ("screen", "confirm"), "unknown group")
    root, tasks = ("e10", SCREEN) if group == "screen" else ("e11", FINAL)
    return [(name, Path("examples")/root/"final"/(name+".json")) for name in tasks]


if __name__ == "__main__":
    sys.addaudithook(offline)
    require("CPE_QA_CONTRACT" not in os.environ, "use the worker CLI for extra QA")
    dest, harness, group = sys.argv[1:]
    run(Path(dest), "q40", sources(group), harness)
