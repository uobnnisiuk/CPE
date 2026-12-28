"""One fresh derivation per recorded opportunity. No acceptance or shipment."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import counterexample as ce, finite, lab_worker, workshop
from cross_e108 import trial
from study_outcome import receipts
from study_workshop import Lineage, ordered
from studio_evidence import snapshot


def starts():
    for era,keys in (("e186",("m1","m2","m3","m4")),("e187",("n1","n2"))):
        for key in keys:
            for arm in ("basefresha","basefreshb"):
                order,data,calls = receipts(Path("records")/era,arm,key)
                nodes = list(ordered(Lineage(**data["trial_graph"])))
                checks = [v["value"] for v in nodes if v["kind"]=="search-input"]
                if not checks:
                    continue
                files, = [n["value"]["files"] for n in nodes if n["kind"]=="use-test"]
                grid = checks[-1]["grid"]
                if checks[-1]["usable"]:
                    choice, = [n["value"]["result"]["value"]["first"] for n in nodes
                               if n["kind"]=="reuse-result"]
                    lane = "axes"
                else:
                    step, = [n["value"] for n in nodes if n["kind"]=="forward-choice"]
                    points = step["report"]["rows"]
                    # Investigate a change of upstream. Never submit this expanded input.
                    grid = [sorted({x+d for x in a for d in (-1,0,1)}) for a in zip(*points,strict=True)]
                    choice = step["decision"]["selected"]
                    lane = "neighborhood"
                require(lab_worker.bounded(grid) and choice,"expected a retained candidate")
                yield key+"-"+arm[-1],era,order,calls[0]["seed"]+4,files,grid,choice,lane


def run(folder,saved=None):
    rows = {}
    for name,_,order,seed,files,grid,first,lane in starts():
        path = folder/name
        record = saved[name] if saved is not None else decode(read(path)) if path.exists() else None
        if saved is not None or path.exists():
            require(type(record) is dict,"missing trial")
        msg = ce.request(order,workshop.experiment_prompt)
        def project(cell,response):
            def sweep(code,axes):
                return cell.tool("L1",finite.DEVICE.spec,code,axes)
            def point(code,xs):
                return cell.tool("L1",workshop.DEVICE.spec,{"probe.py":code},"probe",xs)
            report = ce.investigate(msg["start"]+response,files,grid,first,sweep,point)
            return encode(dict(lane=lane,report=report)).decode()
        row = trial(encode(order),name,(msg,seed),record,maximum=ce.LIMIT,arm="basetrans",
                    projection=project,record_unusable=True)
        if record is None:
            save_new(path,encode(row))
            print(name,row["output"],flush=True)
        else:
            require(encode(record)==encode(row),"changed replay")
        rows[name] = row
    require(len(rows)==7,"different coverage")
    return rows


def score(report,order,accepted):
    def valid(xs):
        return dict(zip(order["fields"],xs,strict=True)) in accepted if xs else None
    return dict(prior=valid(report["first"]),choice=valid(report["selected"]),
                common=valid(report.get("joint",{}).get("first")),
                **{k:valid(v["xs"]) if v else None for k,v in report["pairs"].items()})


def assess(rows,private):
    result = {}
    for name,era,order,*_ in starts():
        tests = snapshot(private/era/"exam",decode(read(Path("records")/era/"results.json"))["criteria"])
        result[name] = score(decode(rows[name]["product"].encode())["report"],order,
                             decode(tests[name.split("-")[0]+".exam.json"]))
    return result


if __name__=="__main__":
    cmd,location,*args = sys.argv[1:]
    path = Path(location)
    if cmd=="run":
        path.mkdir(parents=True,exist_ok=True)
        save_new(path/"trial.json",encode(run(path)))
    else:
        rows = run(path.parent,decode(read(path)))
        sys.stdout.buffer.write(encode(assess(rows,Path(args[0])) if cmd=="assess" else rows))
