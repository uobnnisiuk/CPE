"""Post-closure assistance only. A layout change cannot establish uniqueness."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require
from cpe.studio import library
from exam_studio import evaluate
from studio_evidence import snapshot
from study_movement153 import outcomes
from study_outcome import receipts


def compare(exam=None):
    root = Path("records/e283")
    results = decode(read(root/"results.json"))
    cases = decode(snapshot(exam,results["criteria"])["q1.exam.json"]) if exam else None
    answer = {}
    for mode in ("baseretunea","baseretuneb"):
        order, book, _ = receipts(root,mode,"q1")
        initial = book["current"]
        row = results["arms"][mode]["q1"]
        require(not row["file"] and digest(initial.encode()) == row["grades"]["current"]["product"],
                "different version")
        names = [a["name"] for a in order["api"]]
        head, tail = initial.split("def "+names[1]+"(xs):\n")
        require("xs[:n//2]" in tail.replace(" ",""), "different hypothesis")
        reports = {}
        for change in ("none","second","both"):
            code = initial
            for n in names[{"none":2,"second":1,"both":0}[change]:]:
                line = "def "+n+"(xs):\n"
                code = code.replace(line, line+"    xs = xs[::2] + xs[1::2]\n",1)
            if change!="both":
                require(code.startswith(head),"peer changed")
            screen = library.diagnose(order["api"],code,linked=True)
            require(screen["checked"]==8, "no observation")
            hits = set(range(1,9))-{i for i,_ in screen.get("failures",[])}
            width = 4
            if cases:
                hits = outcomes(order,code,cases)
                require(hits is not None, "inconclusive")
                width = 24
            reports[change] = dict(version=digest(code.encode()),
                counts=[sum(lo<i<=lo+width for i in hits) for lo in (0,width)])
            if cases:
                reports[change]["combined"] = evaluate(order,code,cases)["verdict"]
        answer[mode]=reports
    return answer


if __name__=="__main__":
    sys.stdout.buffer.write(encode(compare(Path(sys.argv[1]) if len(sys.argv)>1 else None)))
