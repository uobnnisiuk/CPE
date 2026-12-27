"""Post-seal diagnostic, no candidates or grades supplied to the production cell."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cross_e108 import trial
from cpe.studio import finite
from cpe.studio.lineage import Lineage
from study_workshop import ordered
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts

ROOT = Path("records/e145")


def proposals(existing=None):
    key = "n1"
    order,data,calls = receipts(ROOT,"constructive",key)
    first = calls[0]
    require([c["seed"] for c in calls]==[71,72,73,74] and first["node"]=="draft","unexpected path")
    graph = Lineage(**data["trial_graph"])
    graph.check()
    grid, = [n["value"]["axes"] for n in ordered(graph) if n["kind"]=="domains"]
    source, = [n["value"]["source"] for n in ordered(graph) if n["kind"]=="predicate"]
    base = calls[-1]["message"]
    require(source==base["start"]+calls[-1]["response"]["text"],"unbound function")
    shown = dict(base,text=base["text"]+"\nFallible earlier interpretation: "+
                 calls[1]["response"]["text"])
    direct = dict(first["message"],text=first["message"]["text"]+
                  "\nA possible test, not executed. Use if helpful.\n"+source)

    def project(cell,reply):
        result = cell.tool("L1",finite.DEVICE.spec,base["start"]+reply,grid)
        if not result["ok"] or not result["value"]["first"]:
            return ""
        return encode(dict(zip(order["fields"],result["value"]["first"],strict=True))).decode()

    rows = {}
    for seed in (74,75):
        for arm,msg in (("blind",base),("shown",shown),("read",direct)):
            name = arm+str(seed)
            rows[name] = trial(encode(order),name,(msg,seed),
                               existing[key][name] if existing else None,
                               record_unusable=True,maximum=840 if arm=="read" else 1200,
                               projection=None if arm=="read" else project)
    return {key:rows}


def assess(rows,exam):
    tests = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    return {key:{name:evaluate(decode(read(Path("examples/e145")/(key+".json"))),row["product"],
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
