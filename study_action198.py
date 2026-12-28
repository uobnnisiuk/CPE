"""Post-seal selection limits, observed edits and actual composition."""
from itertools import product
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from cpe.studio import counterexample
from cross_contract188 import starts as disagreements
from cross_predict191 import starts as declarations
from cross_action198 import predicate
from studio_evidence import snapshot
from study_composition188 import matrix
from study_space186 import flags, metrics
from study_limits194 import limits


def report(rows,private):
    def truth(era,order,key):
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        bank = snapshot(private/era/"exam",pins)
        return {tuple(r[k] for k in order["fields"]) for r in decode(bank[key+".exam.json"])}
    baseline = decode(read(Path("records/e194/transfer.json")))
    prior = decode(read(Path("records/e188/trial.json")))
    reach = limits(private)
    out = {}
    for key,era,order,_,files,grid,_,_ in disagreements():
        if key not in rows:
            continue
        old = prior[key]
        call, = [e["details"] for e in old["events"] if e["event"]=="Inference"]
        src = call["message"]["start"]+call["response"]["text"]
        code = counterexample.program(src,files["probe.py"],"both")
        names = sorted(decode(old["product"].encode())["report"]["joint"]["hits"])
        points = list(map(list,product(*grid)))
        records = matrix(code,points,names)
        accepted = truth(era,order,key.split("-")[0])
        item = out[key] = dict(enough=reach[key]["min_false_support_if_all_valid_kept"]==0,
                               baseline=baseline[key]["plain"])
        a = rows[key]["action"]
        if a is None:
            item["operation"] = "refused"
            continue
        kept = [all(d[k] for k in a["kept"]) for d in records]
        item.update(operation="subset",retained=metrics(points,kept,accepted))
        actual = kept
        if a["extra"]:
            files = predicate(order,a["extra"])
            extra = flags(files,False,points) if files else None
            item.update(operation="change",alone=metrics(points,extra,accepted))
            actual = [x and y for x,y in zip(kept,extra,strict=True)] if extra is not None else None
        item["combined"] = metrics(points,actual,accepted)
    for key,era,order,_,files,first in declarations():
        if key not in rows:
            continue
        a = rows[key]["action"]
        accepted = truth(era,order,key)
        out[key] = dict(enough=reach[key]["valid"]>0,baseline=baseline[key]["plain"],
                        operation="refused" if a is None else "new" if a["new"] else "select",
                        valid=tuple(a["row"]) in accepted if a else None)
    require(out.keys()==rows.keys()==reach.keys(),"coverage")
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(decode(read(Path(sys.argv[1]))),Path(sys.argv[2]))))
