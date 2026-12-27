"""One matched-seed control at the timeout recovery. Never select a new product."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, save_new
from cpe.studio import branching,construct,workshop
from cpe.studio.work import content
from cross_e108 import trial
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts

ROOT = Path("records/e165")


def sample(record=None):
    order,base,a = receipts(ROOT,"replan","n1")
    other,later,b = receipts(ROOT,"rebasefacts","n1")
    target,failed,successful = a[9],b[9],b[10]
    draft = base["attempts"][3]
    require(order==other and draft["text"]==later["attempts"][3]["text"]
            and all(d["attempts"][6]["base"]==4 for d in (base,later))
            and failed["fault"]=="TimeoutError" and failed["message"]==successful["message"]
            and target["seed"]==failed["seed"]==80 and successful["seed"]==81
            and all(c["node"]=="retry" and c["maximum"]==1600
                    for c in (target,failed,successful)),"unmatched intervention")

    draft = dict(draft,units=branching.files(draft["text"],draft["trace"]["calls"]))
    def assemble(raw):
        src=content(raw,order)
        unit=construct.repair_scope(order,draft,src)
        require(unit is not None,"unusable draft")
        return content(workshop.combine(draft,unit,src) if unit else src,order)

    require(assemble(target["response"]["text"])==base["attempts"][6]["text"]
            and assemble(successful["response"]["text"])==later["attempts"][6]["text"],
            "changed integration")
    return trial(encode(order),"matched81",(target["message"],81),record,
                 record_unusable=True,maximum=1600,assemble=assemble)


def report(row,exam=None):
    require(sample(row)==row,"cannot replay")
    order,_,_ = receipts(ROOT,"replan","n1")
    results = decode(read(ROOT/"results.json"))
    for name,code in results["archives"].items():
        require(digest(read(ROOT/(name+".zip")))==code,"changed archive")
    result = dict(row=row,passed=branching.trace(order,row["public"])["passed"] if row["product"] else [])
    if exam:
        cases=snapshot(exam,results["criteria"])
        result["technical"] = evaluate(order,row["product"],decode(cases["n1.exam.json"]))
    return result


if __name__=="__main__":
    cmd,path,*args = sys.argv[1:]
    path = Path(path)
    if cmd=="generate":
        require(not args and not path.exists(),"new run only")
        save_new(path,encode(sample()))
    elif cmd=="grade":
        save_new(Path(args[1]),encode(report(decode(read(path)),Path(args[0]))))
    else:
        require(cmd=="check","command")
        data=decode(read(path))
        expected=report(data["row"],Path(args[0]) if args else None)
        require(all(data[k]==v for k,v in expected.items()),"assessment drift")
        sys.stdout.buffer.write(encode(data))
