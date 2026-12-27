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

ROOT = Path("records/e151")


def proposals(existing=None):
    output = {}
    for item in decode(read(Path("examples/e151/manifest.json")))["orders"]:
        key = item["key"]
        order,data,calls = receipts(ROOT,"shortcircuit",key)
        require([c["seed"] for c in calls]==[71,72,73,74] and
                calls[3]["node"]=="relation" and calls[3]["maximum"]==1200,"unexpected prefix")
        graph = Lineage(**data["trial_graph"])
        graph.check()
        grid, = [n["value"]["axes"] for n in ordered(graph) if n["kind"]=="domains"]
        base = calls[3]["message"]
        shown = dict(base,text=base["text"]+"\nFallible earlier interpretation: "+
                     calls[1]["response"]["text"])

        def project(cell,reply):
            source = base["start"]+reply
            answer = cell.tool("L1",finite.DEVICE.spec,source,grid)
            if not answer["ok"] and answer.get("error")=="ValueError":
                answer = cell.tool("L1",finite.DEVICE.spec,finite.adapt(source),grid)
            if not answer["ok"] or answer["value"]["first"] is None:
                return ""
            return encode(dict(zip(order["fields"],answer["value"]["first"],strict=True))).decode()

        rows = output[key] = {}
        for arm,msg in (("blind",base),("shown",shown)):
            rows[arm] = trial(encode(order),arm,(msg,74),existing[key][arm] if existing else None,
                              record_unusable=True,maximum=1200,projection=project)
    return output


def assess(rows,exam):
    tests = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    return {key:{name:evaluate(decode(read(Path("examples/e151")/(key+".json"))),row["product"],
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
