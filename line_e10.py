"""E10 production. No access to the grading sets or expected private outcomes."""
from pathlib import Path
import os
import sys

from line_e9 import offline, run
from cpe.plant import require

PILOT = ("fleet", "harbor")
FINAL = ("ballot", "canvas", "depot", "index")


def sources(group):
    require(group in ("known", "final"), "unknown group")
    root, tasks = ("e9", PILOT) if group == "known" else ("e10", FINAL)
    return [(t, Path("examples")/root/"final"/(t+".json")) for t in tasks]


if __name__ == "__main__":
    sys.addaudithook(offline)
    require("CPE_QA_CONTRACT" not in os.environ, "use the worker CLI for added QA")
    dest, harness, group = sys.argv[1:]
    run(Path(dest), "q40", sources(group), harness)
