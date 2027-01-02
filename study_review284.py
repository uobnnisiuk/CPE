"""Build the follow-up assignment from completed, distinct regression receipts."""
from decimal import Decimal
from pathlib import Path
import re
import sys

from cpe.plant import decode, encode, read, require
from cpe.studio.tables import catalog
from study_feedback282 import freeze
from study_review282 import summarize

NOTES = """# Concurrent regression runs
The four numbered parts of one suite ran concurrently within each run.
Release identifies the study round, interpreter is the Python version (312 or 314).
ms is elapsed milliseconds per partition. Load and contention were uncontrolled.
There are no timings per individual test.
"""


def transfer(request):
    lines = ["release,interpreter,part,ms"]
    for era in (280,282):
        for py in (312,314):
            text = Path(f"records/e{era}/python{py}.txt").read_text()
            require(text.startswith("Python 3."+str(py)[1:]+".") and text.count("Ran ") == 4, "receipt")
            rows = re.findall(r"^Part (\d+) of 0 through 3 (\d+) tests\n[.]+\n-+\n"
                              r"Ran (\d+) tests in (\d+[.]\d{3})s\n\nOK$",text,re.M)
            require([r[0] for r in rows] == list("0123") and
                    sum(int(r[1]) for r in rows)==1307, "missing partition")
            for part, size, count, seconds in rows:
                require(size==count, "incomplete")
                lines.append(f"{era},{py},{part},{int(Decimal(seconds)*1000)}")
    order = dict(kind="investigation", request=request, files={"notes.md":NOTES,"runs.csv":"\n".join(lines)+"\n"})
    require(catalog(order)["runs"]["types"] == ["int"]*4, "typed durations")
    return order


def study(src):
    setup, report = {}, {}
    for sub, modes in (("",["coverage"]), ("transfer",["prior","coverage"])):
        directory = src/sub
        key = "q1" if sub else "q2"
        raw = read(directory/(key+".json"))
        if sub:
            require(encode(transfer(decode(raw)["request"]))==raw, "unmatched costs")
        else:
            require(raw==read(Path("examples/e282/q2.json")) and
                    decode(read(directory/"criteria.json"))["q2.exam.md"] ==
                    decode(read(Path("examples/e282/criteria.json")))["q2.exam.md"], "changed order")
        root = Path("records/e284")/sub
        result = decode(read(root/"results.json"))
        require(decode(read(directory/"manifest.json"))["modes"] == modes, "changed order of work")
        report[key] = {m:summarize(root,m,key,result["arms"][m][key],setup) for m in modes}
    require(setup["conditions"]==decode(read(Path("records/e282/comparison.json")))["conditions"],
            "different equipment")
    return report


if __name__=="__main__":
    folder = Path("examples/e284")
    if len(sys.argv)==2:
        prep = Path(sys.argv[1])
        freeze(folder/"transfer", prep/"exam", {"q1":transfer((prep/"request.txt").read_text().strip())},
               ["prior","coverage"])
    else:
        sys.stdout.buffer.write(encode(study(folder)))
