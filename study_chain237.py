"""Compare exactly the available local inference prefix with or without a new edge."""
from pathlib import Path
import sys

from cpe.plant import encode,read,require
from study_context235 import assess,cases,study


def cohort():
    yield from cases()
    for b in "ab":
        for key in ("q1","q2"):
            yield f"e236/baseunit{b}/{key}"


if __name__=="__main__":
    report,material = study(cohort,method="composemap",inspection="relation",action="synthesis")
    if sys.argv[1:]:
        pin,root = map(Path,sys.argv[1:])
        require(read(pin)==encode(report),"unfrozen comparison")
        report = assess(material,root)
    sys.stdout.buffer.write(encode(report))
