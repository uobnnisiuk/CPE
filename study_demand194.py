"""Apply retained conditions on the original measured domain. Sealed results only."""
from itertools import product
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from cpe.studio import counterexample, lab_worker
from cross_contract188 import starts as disagreements
from cross_predict191 import starts as declarations
from study_composition188 import matrix
from study_space186 import metrics
from studio_evidence import snapshot


def score(rows,private):
    def truth(era,order,key):
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        held = snapshot(private/era/"exam",pins)
        return {tuple(r[k] for k in order["fields"]) for r in decode(held[key+".exam.json"])}
    result = {}
    past = decode(read(Path("records/e188/trial.json")))
    for name,era,order,_,files,grid,first,lane in disagreements():
        if name not in rows:
            continue
        old = past[name]
        call, = [e["details"] for e in old["events"] if e["event"]=="Inference"]
        raw = call["message"]["start"]+call["response"]["text"]
        code = counterexample.program(raw,files["probe.py"],"both")
        joint = decode(old["product"].encode())["report"]["joint"]
        keys = sorted(joint["hits"])
        points = list(map(list,product(*grid)))
        require(len(points)<=4096,"domain drift")
        flags = matrix(code,points,keys)
        require({k:sum(r[k] for r in flags) for k in keys}==joint["hits"] and
                sum(all(r.values()) for r in flags)==joint["matched"],"not same evidence")
        good = truth(era,order,name.split("-")[0])
        def apply(required):
            if not required:
                return None
            return metrics(points,[all(r[k] for k in required) for r in flags],good)
        result[name] = dict(lane=lane,prior=apply(["kept"]),joint=apply(keys),
            plain=apply(rows[name]["plain_decision"]),read=apply(rows[name]["read_decision"]))
    for key,era,order,_,files,first in declarations():
        if key not in rows:
            continue
        good = truth(era,order,key)
        item = result[key] = dict(prior=tuple(first) in good)
        for arm in ("plain","read"):
            proposed = rows[key][arm+"_decision"]
            if proposed is None:
                item[arm] = None
                continue
            check = lab_worker.run(files,"probe",proposed)
            require(check["ok"] and check["value"] is True,"lost support")
            item[arm] = dict(changed=first!=proposed,valid=tuple(proposed) in good)
    require(rows.keys()==result.keys(),"coverage")
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(score(decode(read(Path(sys.argv[1]))),Path(sys.argv[2]))))
