"""Diagnose premature stopping on every previously supported fresh draft."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import predict, workshop, lab_worker
from cross_e108 import trial
from study_outcome import receipts
from study_workshop import Lineage, ordered
from studio_evidence import snapshot


def starts():
    for era in ("e186","e187","e189"):
        root = Path("records")/era
        past = decode(read(root/"space.json"))
        for key,d in past.items():
            for mode in ("basefresha","basefreshb"):
                if d["arms"][mode].get("trial",{}).get("choice")!="current":
                    continue
                order,data,calls = receipts(root,mode,key)
                nodes = list(ordered(Lineage(**data["trial_graph"])))
                files, = [n["value"]["files"] for n in nodes if n["kind"]=="use-test"]
                base, = [n["value"] for n in nodes if n["kind"]=="draft-check"]
                require(base["choice"]=="current" and len(calls)==3,"unmatched initial state")
                first = [base["rows"]["current"][k] for k in order["fields"]]
                yield key,era,order,calls[0]["seed"]+3,files,first


def run(folder,saved=None):
    rows = {}
    for key,_,order,seed,files,first in starts():
        require(key not in rows,"ambiguous draft")
        other = predict.alternatives(files,first,lab_worker.run)
        item = dict(first=first,others=other)
        rows[key] = item
        if not other:
            continue
        path = folder/key
        old = saved[key]["trial"] if saved is not None else decode(read(path)) if path.exists() else None
        if saved is not None or path.exists():
            require(type(old) is dict,"missing trial")
        msg = predict.request(order,workshop.experiment_prompt)
        def project(cell,response):
            def measure(program,entry,xs):
                return cell.tool("L1",workshop.DEVICE.spec,program,entry,xs)
            report = predict.reconsider(order["fields"],first,other,files,msg["start"]+response,measure)
            return encode(report).decode()
        row = trial(encode(order),key,(msg,seed),old,maximum=predict.LIMIT,arm="basetrans",
                    projection=project,record_unusable=True)
        if old is None:
            save_new(path,encode(row))
            print(key,row["output"],flush=True)
        item["trial"] = row
    require(len(rows)==4 and (saved is None or encode(rows)==encode(saved)),"pilot coverage")
    return rows


def assess(rows,private):
    report = {}
    for key,era,order,*_ in starts():
        tests = snapshot(private/era/"exam",decode(read(Path("records")/era/"results.json"))["criteria"])
        accepted = decode(tests[key+".exam.json"])
        def valid(p):
            return dict(zip(order["fields"],p,strict=True)) in accepted
        entry = rows[key]
        choice = decode(entry["trial"]["product"].encode())["selected"] if "trial" in entry else entry["first"]
        report[key] = dict(prior=valid(entry["first"]),selected=valid(choice),
                           other_valid=sum(map(valid,entry["others"])) if entry["others"] is not None else None)
    return report


if __name__=="__main__":
    cmd,location,*args = sys.argv[1:]
    path = Path(location)
    if cmd=="run":
        path.mkdir(parents=True,exist_ok=True)
        save_new(path/"pilot.json",encode(run(path)))
    else:
        rows = run(path.parent,decode(read(path)))
        sys.stdout.buffer.write(encode(assess(rows,Path(args[0])) if cmd=="assess" else rows))
