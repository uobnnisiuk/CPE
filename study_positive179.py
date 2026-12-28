"""Reference responses only. Separate from release authority and all production."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require
from cpe.studio.design import read_design
from exam_studio import evaluate
from studio_evidence import criteria, snapshot


def reference(root):
    source = Path("examples/e179")
    orders = {k:read(source/(k+".json")) for k in ("g1","g2","g3")}
    tests = snapshot(root/"exam",criteria(source,orders))
    rows = {}
    for key, raw in orders.items():
        order = decode(raw)
        answer = read(root/"positive"/(key+".txt"))
        text = answer.decode()
        submitted = read_design(order,text)
        allowed = decode(tests[key+".exam.json"])
        result = evaluate(order,text,allowed)
        require(result["verdict"] in ("Pass","Fail"), "inconclusive reference")
        passed = result["verdict"]=="Pass"
        require((submitted in allowed)==passed, "conflicting assessment")
        rows[key] = dict(order=digest(raw),response=digest(answer),
                         interface=submitted is not None,passed=passed)
    return dict(reference_only=True, orders=rows, passed=sum(r["passed"] for r in rows.values()))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(reference(Path(sys.argv[1]))))
