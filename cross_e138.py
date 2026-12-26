"""Frozen first-operation diagnostics, never a source for a production decision."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import smt, instruments
from cpe.studio.design import read_design
from cross_e108 import trial
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts

ROOT = Path("records/e138")


def proposals(existing=None):
    output = {}
    for key in sorted(decode(read(ROOT/"results.json"))["arms"]["translate"]):
        order,_,calls = receipts(ROOT,"translate",key)
        first = calls[0]["message"]
        steps = [c for c in calls if c["node"]=="constraints"]
        require(steps and steps[0]["seed"]==73,"model prefix")
        prefix = "".join("(declare-const "+k+" Int)\n" for k in order["fields"])
        msg = steps[0]["message"]
        require(msg["text"].endswith(prefix),"fields")

        def project(cell,response):
            reply = cell.tool("L1",smt.DEVICE.spec,prefix+msg["start"]+response)
            if reply["status"]=="unknown":
                reply = cell.tool("L1",smt.DEVICE.spec,prefix+msg["start"]+response,"simple")
            if reply["status"]!="sat":
                return ""
            text = encode({k:reply["model"][k] for k in order["fields"]}).decode()
            return text if read_design(order,text) else ""

        row = output[key] = {}
        # Same seeds through the final production translation. Remove history
        # without changing the seed, initial mapping or declaration prefix.
        for step in calls[1:]:
            seed = step["seed"]
            plans = [("direct",first,None,840)]
            if step["node"]=="constraints" and seed>73:
                plans.append(("fresh",msg,project,1150))
            for name,prompt,projection,maximum in plans:
                label = name+str(seed)
                record = existing[key][label] if existing else None
                row[label] = trial(encode(order),label,(prompt,seed),record,record_unusable=True,
                                   maximum=maximum,projection=projection)
    require(len(output)==3,"coverage")
    return output


def assess(rows,exam):
    tests = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    return {key:{name:evaluate(decode(read(Path("examples/e138")/(key+".json"))),row["product"],
                               decode(tests[key+".exam.json"])) for name,row in plans.items()}
            for key,plans in rows.items()}


if __name__=="__main__":
    cmd,path,*args = sys.argv[1:]
    path = Path(path)
    if cmd=="generate":
        require(not path.exists(),"existing file")
        save_new(path,encode(proposals()))
    elif cmd=="grade":
        rows = decode(read(path))
        require(proposals(rows)==rows,"replay")
        save_new(Path(args[1]),encode(dict(rows=rows,grades=assess(rows,Path(args[0])))))
    elif cmd=="check":
        data = decode(read(path))
        rows = data["rows"]
        require(proposals(rows)==rows,"replay")
        if args:
            require(data["grades"]==assess(rows,Path(args[0])),"scores")
        sys.stdout.buffer.write(encode({k:{m:dict(
            passed=data["grades"][k][m]["verdict"]=="Pass",available=bool(v["product"]),
            tokens=v["input"]+v["output"],wall_ns=v["wall_ns"]) for m,v in a.items()}
            for k,a in rows.items()}))
    else:
        raise ValueError(cmd)
