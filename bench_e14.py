"""Precommitted paired trials for alternative plans on one external contract."""
from pathlib import Path
import sys

from cpe.plant import decode, read
from order_trials import Case, run

VERSIONS = {"old": "7f4c95a5476060de23f7ec99fae6ef0fb5ffb483",
            "new": "65d26874c882e50e0fba1879a218709110216a62"}
DATA = Path("examples/e14")


def schedule():
    tasks = decode(read(DATA/"orders.json"))
    for cycle in range(4):
        for name in ("course", "charge", "water", "build"):
            for arm in (("new", "old") if cycle % 2 else ("old", "new")):
                yield Case(f"{arm}-{name}-{cycle}", DATA/(name+".csv"), tasks[name], VERSIONS[arm])


if __name__ == "__main__":
    run(Path(sys.argv[1]), schedule())
