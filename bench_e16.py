"""Isolate L2 execution control. The cohort is determined before grading."""
from pathlib import Path
import sys
from cpe.plant import decode, read
from order_trials import Case, run

VERSIONS = {"old": "2fbc5a487477afe4666b78dffc9c7202b1fbd11c",
            "new": "5341dc42cbbb3ff1fe04fc3459899fffe60e065b"}
PILOT = (("e15", "freight"), ("e15", "clinic"), ("e14", "water"), ("e14", "build"))
FINAL = (("e16", "coast"), ("e16", "choir"))


def schedule(phase):
    tasks, cycles = {"pilot": (PILOT, 2), "final": (FINAL, 5)}[phase]
    for i in range(cycles):
        for era, key in tasks:
            data = Path("examples")/era
            orders = decode(read(data/"orders.json"))
            source = data/(key+(".csv" if era == "e14" else ".zip"))
            for arm in (("new", "old") if i%2 else ("old", "new")):
                yield Case(f"{arm}-{key}-{i}", source, orders[key], VERSIONS[arm])


if __name__ == "__main__":
    run(Path(sys.argv[1]), schedule(sys.argv[2]))
