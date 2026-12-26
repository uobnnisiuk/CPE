"""Bounded, post-seal predicate audit against the separately authored feasible sets."""
from pathlib import Path
import sys
from math import prod

from cpe.plant import decode,digest,encode,read,require,version
from cpe.studio import finite, ground, lab_worker
from cpe.studio.lineage import Lineage
from study_workshop import ordered
from study_outcome import receipts


def audit(order,data,calls,allowed):
    fields = order["fields"]
    graph = Lineage(**data["trial_graph"])
    graph.check()
    tools = iter(c for c in calls if c["device"]==finite.DEVICE.identity)
    coverage = []
    tested = {}
    for node in ordered(graph):
        v,kind = node["value"],node["kind"]
        if kind=="domains":
            require(v["order"]==version(order) and fields==v["fields"],"axis order")
        if kind=="predicate":
            require(v["request"]==version(order),"changed order")
        if kind not in ("point","sweep"):
            continue
        predicate = graph.get(v["predicate"])["value"]
        axes = graph.get(predicate["domain"])["value"]["axes"]
        source = predicate["source"]
        require(lab_worker.bounded(axes),"invalid search")
        if kind=="point":
            obs = graph.get(v["observation"])["value"]
            require(obs["entry"]=="probe" and obs["files"]=={"probe.py":version(source)}
                    and obs["xs"]==[v["row"][k] for k in fields] and
                    ground.checks(obs["result"])==v["tests"],"experiment linkage")
            if v["role"]=="current":
                require(decode(data["first"].encode())==v["row"],"stale current")
            else:
                require(tested[v["predicate"]]==v["row"] and v["tests"]
                        and all(v["tests"].values()),"retest")
            continue
        tool = next(tools)
        require(predicate["domain"]==v["domain"] and tool["inputs"]==version([source,axes])
                and version(v["result"])==version(tool["result"]),"wrong sweep")
        if not v["result"]["ok"]:
            coverage.append(dict(status="unavailable"))
            continue
        value = v["result"]["value"]
        require(value["visited"]==prod(map(len,axes)),"incomplete enumeration")
        selected = value["first"]
        if selected is not None:
            tested[v["predicate"]] = dict(zip(fields,selected,strict=True))
        hits = inside = failed = 0
        for row in allowed:
            xs = [row[k] for k in fields]
            if all(x in axis for x,axis in zip(xs,axes,strict=True)):
                inside += 1
                result = ground.checks(lab_worker.run({"probe.py":source},"probe",xs,trace=False))
                if result is None:
                    failed += 1
                elif all(result.values()):
                    hits += 1
        coverage.append(dict(status="available",visits=value["visited"],matched=value["matched"],
                 missing_domain=len(allowed)-inside,unconfirmed=failed,
                 rejected=inside-hits-failed,correct=hits,
                 excess=None if failed else value["matched"]-hits,
                 first_valid=tested.get(v["predicate"]) in allowed if selected else None))
    require(next(tools,None) is None,"unattributed tool")
    for draft in data["attempts"]:
        if draft["plan"]["route"]=="enumerated":
            origin = graph.get(graph.get(draft["candidate"])["parents"][-1])
            require(origin["kind"]=="sweep" and
                    decode(draft["text"].encode())==tested[origin["value"]["predicate"]],"projection")
    return coverage


def study(exam,era="e144",mode="constructive"):
    from zipfile import ZipFile
    p = Path("records")/era
    report = {}
    for name,pin in decode(read(Path("examples")/era/"criteria.json")).items():
        raw = read(exam/name)
        require(digest(raw)==pin,"changed exam")
        key = name.split(".")[0]
        order,data,_ = receipts(p,mode,key)
        with ZipFile(p/(mode+".zip")) as z:
            events = map(decode,z.read(key+"/runs/job/events.jsonl").splitlines())
            tools = [e["details"] for e in events if e["event"]=="Tool"]
        report[key] = audit(order,data,tools,decode(raw))
    return report


if __name__=="__main__":
    root = Path(sys.argv[1])
    results = study(root) if len(sys.argv)==2 else {
        mode:study(root,sys.argv[2],mode) for mode in ("constructive","compactcase")}
    sys.stdout.buffer.write(encode(results))
