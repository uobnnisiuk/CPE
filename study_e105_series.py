"""Matched prefix, counterexample, public retest and full independent outcome."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, read, require, version
from study_e104_series import comparison, report


def trace(era, key, mode):
    root = Path("records")/era
    with ZipFile(root/(mode+".zip")) as z:
        prefix = key+"/runs/job/"
        data = decode(z.read(prefix+"g3.json"))["material"]
        calls = []
        for line in z.read(prefix+"events.jsonl").splitlines():
            event = decode(line)
            if event["event"] == "Inference":
                calls.append(version({k:v for k,v in event["details"].items() if k!="elapsed_ns"}))
    nodes = (data or {}).get("trial_graph",{}).get("nodes",{}).values()
    evidence = {n["kind"]:n["value"] for n in nodes
                if n["kind"] in ("prediction","measure","counterexample","retest","alternate","comparison")}
    shared = [dict(product=version(r["text"]), checks=version(r["screen"]), selected=r["selected"])
              for r in (data or {}).get("attempts",[])]
    return calls, shared, evidence


def compare():
    history = report()
    require(history==decode(read(Path("records/e104/series.json"))),"past changed")
    costs = Counter(history["all_runs"])
    root, ref = Path("examples/e105"), Path("examples/e103")
    orders = decode(read(root/"manifest.json"))["orders"]
    require(orders == decode(read(ref/"manifest.json"))["orders"] and
            read(root/"criteria.json")==read(ref/"criteria.json"), "different trial")
    follow = {}
    for spec in orders:
        pin, key = spec["sha256"], spec["key"]
        signatures, arms = [], []
        for era,mode in (("e103","fork"), ("e103","crosscheck"), ("e105","anticipate")):
            match, row, resources = comparison(era,key,pin,mode)
            signatures.append(match)
            calls, drafts, evidence = trace(era,key,mode)
            if mode=="fork":
                shared_calls, shared_drafts = calls,drafts
            row.update(same_inference_prefix=shared_calls==calls[:len(shared_calls)],
                       same_public_prefix=shared_drafts==drafts[:len(shared_drafts)],
                       shared_calls=len(shared_calls), shared_drafts=len(shared_drafts),
                       observation=version(evidence.get("measure")) if "measure" in evidence else None,
                       predictions=evidence.get("prediction"), change=evidence.get("counterexample"),
                       reproduced=evidence.get("retest",{}).get("prediction_met"))
            if era=="e105":
                for field in list(costs):
                    costs[field]+=resources[field]
            arms.append(row)
        require(signatures[0]==signatures[1]==signatures[2],"equipment, seed or first output drift")
        follow[key] = dict(arms=arms, input=pin,
                           identical_observation=bool(arms[1]["observation"] and
                               arms[1]["observation"]==arms[2]["observation"]))
    return dict(first_encounters=history["first_encounters"], all_runs=costs, follow_up=follow)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(compare()))
