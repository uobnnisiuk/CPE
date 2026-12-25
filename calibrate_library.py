"""Offline reachability check. Private controls and acceptance cases never enter a workspace."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require
from cpe.studio import inspection, instruments
from exam_studio import evaluate
from studio_evidence import criteria, snapshot


def check(source, exam):
    original = read(exam.parent/"controls.json")
    controls = decode(original)
    orders = {k["key"]:read(source/(k["key"]+".json"))
              for k in decode(read(source/"manifest.json"))["orders"]}
    tests = snapshot(exam,criteria(source,orders))
    require(controls.keys()==orders.keys(),"control coverage")
    entries = {}
    for k,raw in orders.items():
        order = instruments.validate(decode(raw))
        cases = decode(tests[k+".exam.json"])
        results = []
        for module in controls[k]:
            results.append([instruments.incident(order,module)["verdict"],
                            inspection.inspect(order,module)["verdict"],
                            evaluate(order,module,cases)["verdict"]])
        require(results==[["Pass"]*3,["Pass","Pass","Fail"]],"positive or blind negative")
        entries[k] = dict(sha256=digest(raw),outcomes=results)
    return dict(controls=digest(original),tasks=entries)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(check(*map(Path,sys.argv[1:]))))
