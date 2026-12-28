"""After *all* decisions are sealed: is recovery possible by selection alone?

For a conjunction to retain every valid point in the measured set, each
required flag must hold at every one of them. Requiring all such flags
minimizes false positives subject to zero false negatives on this set.
Publish only counts, never the chosen flags. This is not an operating rule.
"""
from itertools import product
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from cpe.studio import counterexample, lab_worker, predict
from cross_contract188 import starts as disagreements
from cross_predict191 import starts as declarations
from studio_evidence import snapshot
from study_composition188 import matrix


def limits(private):
    def accepted(era,order,key):
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        held = snapshot(private/era/"exam",pins)
        return {tuple(row[k] for k in order["fields"]) for row in decode(held[key+".exam.json"])}

    result = {}
    sealed = decode(read(Path("records/e194/sessions.json")))
    past = decode(read(Path("records/e188/trial.json")))
    for name,era,order,_,files,grid,_,_ in disagreements():
        if name not in sealed:
            continue
        old = past[name]
        call, = [e["details"] for e in old["events"] if e["event"]=="Inference"]
        raw = call["message"]["start"]+call["response"]["text"]
        code = counterexample.program(raw,files["probe.py"],"both")
        keys = sorted(decode(old["product"].encode())["report"]["joint"]["hits"])
        rows = list(product(*grid))
        require(0<len(rows)<=4096 and len(set(rows))==len(rows),"grid")
        flags = matrix(code,list(map(list,rows)),keys)
        valid = accepted(era,order,name.split("-")[0])
        require(valid and valid<=set(rows),"outside domain")
        pairs = list(zip(rows,flags,strict=True))
        eligible = [k for k in keys if all(f[k] for x,f in pairs if x in valid)]
        bad = sum(x not in valid and all(f[k] for k in eligible) for x,f in pairs)
        result[name] = dict(points=len(rows),valid=len(valid),
                            min_false_support_if_all_valid_kept=bad if eligible else None)
    for key,era,order,_,files,first in declarations():
        if key not in sealed:
            continue
        options = [first,*predict.alternatives(files,first,lab_worker.run)]
        good = accepted(era,order,key)
        result[key] = dict(options=len(options),valid=sum(tuple(o) in good for o in options))
    require(result.keys()==sealed.keys(),"opportunity coverage")
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(limits(Path(sys.argv[1]))))
