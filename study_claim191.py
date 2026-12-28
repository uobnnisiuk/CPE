"""Would a single-field challenge at the end have flagged a correct delivery?

Post-seal diagnostic only. The worker sees the old checker and the public
candidate's neighbours. No accepted set enters the worker.
"""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from cpe.studio import design, lab_worker, predict
from study_outcome import receipts
from study_workshop import Lineage, ordered
from studio_evidence import snapshot


def study(private):
    result = {}
    for era in ("e186","e187","e189","e191"):
        root = Path("records")/era
        results = decode(read(root/"results.json"))
        tests = snapshot(private/era/"exam",results["criteria"])
        cohort = result[era] = {}
        for arm in ("basefresha","basefreshb"):
            for key,release in results["arms"][arm].items():
                order,data,_ = receipts(root,arm,key)
                nodes = ordered(Lineage(**data["trial_graph"]))
                programs = [n["value"]["files"] for n in nodes if n["kind"]=="use-test"]
                fields = order["fields"]
                final = design.read_design(order,data["current"])
                row = cohort[key+"-"+arm[-1]] = dict(final=release["grades"]["current"]["passed"],
                                                      checker=bool(programs))
                if not programs or not final:
                    continue
                files, = programs
                start = [final[k] for k in fields]
                raw = lab_worker.run(files,"probe",start)
                if not raw["ok"] or type(raw.get("value")) is not bool:
                    continue
                row["supports"] = raw["value"]
                if not row["supports"]:
                    continue
                variants = predict.alternatives(files,start,lab_worker.run)
                if variants is None:
                    continue
                accepted = decode(tests[key+".exam.json"])
                require(row["final"]==(final in accepted),"score mismatch")
                row["alternatives"] = [
                    dict(field=next(k for k,x,y in zip(fields,start,v,strict=True) if x!=y),
                         valid=dict(zip(fields,v,strict=True)) in accepted)
                    for v in variants]
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]))))
