"""Post-hoc only: could the observed all-negative probe itself build a proposal?"""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import candidates, finite, ground, lab_worker
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts
from study_workshop import Lineage, ordered


def replay(order,rows,files):
    fields = order["fields"]
    grid = [sorted({row[k] for row in rows.values()}) for k in fields]
    report = dict(grid=grid,program=version(files))
    head = ground.HEADER+finite.unpack(fields)
    require(files["probe.py"].startswith(head),"wrong binding")
    if lab_worker.bounded(grid):
        source = finite.adapter(fields)+files["probe.py"].removeprefix(head)
        result = finite.sweep(source,grid)
        report["search"] = result
        if result["ok"] and (xs:=result["value"]["first"]):
            check = candidates.boolean(lab_worker.run(files,"probe",xs))
            if check=={"feasible":True}:
                report["product"] = dict(zip(fields,xs,strict=True))
    return report


def study(private=None):
    root = Path("records/e183")
    results = decode(read(root/"results.json"))
    output = {}
    for arm,items in results["arms"].items():
        for key in items:
            order,data,_ = receipts(root,arm,key)
            if not data:
                continue
            graph = Lineage(**data["trial_graph"])
            graph.check()
            for n in ordered(graph):
                v = n["value"]
                if n["kind"]=="comparison" and v["choice"]=="none":
                    files = graph.get(v["program"])["value"]["files"]
                    r = replay(order,v["rows"],files)
                    if private and "product" in r:
                        exam = snapshot(private,results["criteria"])
                        r["verdict"] = evaluate(order,encode(r["product"]).decode(),
                                                 decode(exam[key+".exam.json"]))["verdict"]
                    output.setdefault(key,{}).setdefault(arm,[]).append(r)
    return output


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(*map(Path,sys.argv[1:]))))
