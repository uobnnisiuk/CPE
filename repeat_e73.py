"""Additional diagnosis on sealed non-releasable programs. Never select a lucky repetition."""
from collections import Counter
from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.instruments import incident
from exam_studio import evaluate
from quarantine_e73 import accounting


def diagnose(exam_root=None):
    folder = Path("records/e73y")
    accounting(folder)
    bank = None
    if exam_root:
        tests = read(exam_root/"task.exam.json")
        require(decode(read(Path("examples/e73y/criteria.json")))["task.exam.json"]==digest(tests),
                "wrong test bank")
        bank = decode(tests)
    results = {}
    with ZipFile(BytesIO(read(folder/"unreleased.zip"))) as z:
        for arm in ("loom","refit"):
            order = decode(z.read(arm+"/input.json"))
            work = decode(z.read(arm+"/g3.json"))["material"]
            data = results[arm] = {}
            if work:
                ws = work["workspace"]
                for v in ws["versions"]:
                    program = ws["shelf"][v["name"]]
                    outcomes = [incident(order,program) for _ in range(8)]
                    row = dict(digest=version(program), public_verdicts=Counter(s["verdict"] for s in outcomes),
                               distinct_diagnostics=len({version(s) for s in outcomes}),
                               original_reproduced=sum(encode(s)==encode(v["check"]) for s in outcomes))
                    if bank:
                        row["independent"] = Counter(evaluate(order,program,bank)["verdict"] for _ in range(4))
                    data[v["name"]] = row
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(encode(diagnose(Path(sys.argv[1]) if len(sys.argv)>1 else None)))
