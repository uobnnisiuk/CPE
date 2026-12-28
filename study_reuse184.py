"""Separate the opportunity, the supported assignment and actual completion."""
from itertools import product
from math import prod
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import candidates, design, finite, ground, lab_worker
from study_outcome import receipts
from study_workshop import Lineage, ordered
from studio_evidence import snapshot


def assess(grid,fields,files,accepted):
    # Inputs come from the original campaign alone. No private data in lab calls.
    if prod(map(len,grid))>256:
        return None
    counts = dict(visited=0,unobserved=0,supported=0)
    labels = []
    for xs in product(*grid):
        counts["visited"] += 1
        test = candidates.boolean(lab_worker.run(files,"probe",list(xs)))
        if test is None:
            counts["unobserved"] += 1
        else:
            counts["supported"] += test["feasible"]
            labels.append((dict(zip(fields,xs,strict=True)),test["feasible"]))
    if accepted is not None:
        counts["false_positive"] = sum(flag and row not in accepted for row,flag in labels)
        counts["false_negative"] = sum(not flag and row in accepted for row,flag in labels)
    return counts


def trace(root,arm,key,accepted):
    order,data,_ = receipts(root,arm,key)
    if not data:
        return None
    fields = order["fields"]
    graph = Lineage(**data["trial_graph"])
    graph.check()
    final = design.read_design(order,data["current"])
    first = None
    report = dict(check=None,searches=[],adoption=None,stop=data["stop"])
    for node in ordered(graph):
        kind,v = node["kind"],node["value"]
        if kind=="formulation" and first is None:
            first = v["result"]["status"]
        if kind in ("draft-check","comparison"):
            files = graph.get(v["program"])["value"]["files"]
            rows = v["rows"]
            require(rows.get("current")==design.read_design(order,data["first"]),"changed draft")
            for label,ref in v["samples"].items():
                obs = graph.get(ref)["value"]
                require(obs["xs"]==[rows[label][k] for k in fields] and
                        obs["files"]=={"probe.py":version(files["probe.py"])} and
                        candidates.boolean(obs["result"])==v["checks"][label],"detached observation")
            if kind=="draft-check":
                require(first in ("invalid","unsat") and set(rows)=={"current"}
                        and candidates.decide(v["checks"])==v["choice"],"unjustified check")
            report["check"] = dict(type=kind,choice=v["choice"],program=version(files))
        if kind=="search-input":
            require(report["check"]["choice"]=="none","no negative finding")
            grid = v["grid"]
            if v["method"]=="offers":
                require(grid==[sorted({row[k] for row in rows.values()}) for k in fields],
                        "pool mismatch")
            head = ground.HEADER+finite.unpack(fields)
            source = files["probe.py"]
            wrapper = finite.adapter(fields)+source.removeprefix(head)
            require(source.startswith(head) and version(source)==v["source"]
                    and version(wrapper)==v["wrapper"] and lab_worker.bounded(grid)==v["usable"],
                    "different checker or range")
            step = dict(method=v["method"],usable=v["usable"])
            if accepted is not None and v["usable"]:
                inside = [all(row[k] in axis for k,axis in zip(fields,grid,strict=True))
                          for row in accepted]
                step.update(any_valid_inside=any(inside),any_valid_outside=not all(inside))
            report["searches"].append(step)
        if kind=="reuse-result":
            result = v["result"]
            step.update(result=result,points=assess(grid,fields,files,accepted))
        if kind=="rechecked":
            obs = graph.get(v["measurement"])["value"]
            require(obs["xs"]==result["value"]["first"]==[v["row"][k] for k in fields]
                    and obs["files"]=={"probe.py":version(source)}
                    and candidates.boolean(obs["result"])=={"feasible":True},"unconfirmed assignment")
            report["adoption"] = dict(route=step["method"],reflected=v["row"]==final)
        if kind=="installation" and report["adoption"]:
            report["adoption"].update(active=v["proposal"]==v["active"],changed=v["changed"])
    report["initial_status"] = first
    return report


def report(private):
    root = Path("records/e184")
    results = decode(read(root/"results.json"))
    exams = snapshot(private,results["criteria"]) if private else None
    return {arm:{key:trace(root,arm,key,decode(exams[key+".exam.json"]) if exams else None)
                 for key in items} for arm,items in results["arms"].items() if arm.startswith("basereuse")}


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]) if len(sys.argv)>1 else None)))
