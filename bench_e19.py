"""Paired whole-order experiment across both affected graph families."""
from pathlib import Path
import sys

from cpe.plant import decode, read
from order_trials import Case, run

BEFORE = "7851b79646aae88df34ca247672921db65022178"
AFTER = "c2521b7b6932f526eb37472704c46a625583a6bf"
PILOT = (("e17", ("issue", "museum", "survey", "render")),
         ("e18", ("scans", "flora", "builds", "transitlog")),
         ("e18/checks", ("ink", "renderfarm")))
NEW = (("e19", ("caption", "workshop", "librarylog", "ticketsales")),)


def schedule(phase):
    lots, cycles = {"pilot": (PILOT, 1), "final": (NEW, 4)}[phase]
    for i in range(cycles):
        for series, names in lots:
            data = Path("examples")/series
            orders = decode(read(data/"orders.json"))
            for name in names:
                source, = data.glob(name+".*")
                pair = [("old", BEFORE), ("new", AFTER)]
                for arm, ref in (reversed(pair) if i%2 else pair):
                    yield Case(f"{arm}-{name}-{i}", source, orders[name], ref)


if __name__ == "__main__":
    run(Path(sys.argv[1]), schedule(sys.argv[2]))
