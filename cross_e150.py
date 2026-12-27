"""Post-seal diagnostic, no candidates or grades supplied to the production cell."""
from pathlib import Path
import sys

from cpe.plant import version, decode, encode, read, require, save_new
from cross_e108 import trial
from cpe.studio import finite
from cpe.studio.lineage import Lineage
from study_workshop import ordered
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts

ROOT = Path("records/e149")


def proposals(existing=None):
    key = "v2"
    order,data,calls = receipts(ROOT,"progressive",key)
    alt,other,second = receipts(ROOT,"reconstruct",key)
    direct,base = calls[0],calls[5]
    require(order==alt and direct["node"]=="draft" and direct["maximum"]==840 and
            base["node"]==second[6]["node"]=="relation" and
            (base["seed"],second[6]["seed"])==(76,77) and
            base["maximum"]==second[6]["maximum"]==1600 and
            base["message"]==second[6]["message"],"different independent prompts")
    grids = []
    for material in (data,other):
        graph = Lineage(**material["trial_graph"])
        graph.check()
        grid, = [n["value"]["axes"] for n in ordered(graph) if n["kind"]=="domains"]
        grids.append(grid)
    require(grids[0]==grids[1],"different ranges")
    require(second[5]["node"]=="simulate","missing intervention")

    def project(cell,reply):
        result = cell.tool("L1",finite.DEVICE.spec,base["message"]["start"]+reply,grid)
        if not result["ok"] or not result["value"]["first"]:
            return ""
        return encode(dict(zip(order["fields"],result["value"]["first"],strict=True))).decode()

    rows = {}
    for seed in (76,77,78):
        for arm,call in (("check",base),("direct",direct)):
            name = arm+str(seed)
            rows[name] = trial(encode(order),name,(call["message"],seed),
                               existing[key][name] if existing else None,
                               record_unusable=True,maximum=call["maximum"],
                               projection=None if arm=="direct" else project)
    return {key:rows}


def same_code(name,row):
    if name not in ("check76","check77"):
        return None
    _,_,calls = receipts(ROOT,"progressive" if name=="check76" else "reconstruct","v2")
    old = calls[5 if name=="check76" else 6]
    repeat, = [e["details"] for e in row["events"] if e["event"]=="Inference"]
    return version(old["response"]["text"])==version(repeat["response"]["text"])



def assess(rows,exam):
    tests = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    return {key:{name:evaluate(decode(read(Path("examples/e149")/(key+".json"))),row["product"],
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
            identical=same_code(m,v),tokens=v["input"]+v["output"],wall_ns=v["wall_ns"]) for m,v in a.items()}
            for k,a in rows.items()}))
    else:
        raise ValueError(cmd)
