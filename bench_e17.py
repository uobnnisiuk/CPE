"""Run sealed selection orders. No grading information enters production."""
from pathlib import Path
import sys

from cpe.plant import decode, read
from order_trials import Case, run

BEFORE = "3ccdb1328806c967de9a28c289272e14745d2ac6"
AFTER = "df8ee9d4510b55028b73efd2063ff5ee1287a954"
DATA = Path("examples/e17")


def schedule():
    jobs = decode(read(DATA/"orders.json"))
    for name in ("issue", "museum", "survey", "render"):
        for arm, ref in (("old", BEFORE), ("new", AFTER)):
            yield Case(arm+"-"+name, DATA/(name+".csv"), jobs[name], ref)


if __name__ == "__main__":
    run(Path(sys.argv[1]), schedule())
