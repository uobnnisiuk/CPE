"""Separate post-comparison scoring. Never add these to the locked four orders."""
from pathlib import Path
import sys

import grade_e10
from grade_pilot_e10 import subset

TASKS = ("ballot", "depot", "index")


def main(runs, held, output):
    subset(grade_e10, TASKS, runs, held, output)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
