"""Reconcile delivery, intermediate work and budget across sealed campaigns."""
import sys

from cpe.plant import decode, encode, require, version
from cpe.studio import pattern
from study_e69 import reconcile
from trace_actions import compare


def inspect(era, arm, key, archive, checks):
    label = "/".join((era,arm,key))
    base = key+"/runs/job/"
    work = decode(archive.read(base+"g3.json"))["material"]
    events = list(map(decode, archive.read(base+"events.jsonl").splitlines()))
    tools = [e["details"] for e in events if e["event"]=="Tool"]
    info = checks[label] = dict(devices=[t["device"] for t in tools],isolated_runs={})
    for t in tools:
        name, report = t["device"], t["result"]
        if "executions" in report or "runs" in report:
            counts = info["isolated_runs"]
            counts[name] = counts.get(name,0)+report.get("executions",report.get("runs",0))
    if not work:
        info["missing"] = True
        return
    ws = work["workspace"]
    info["editions"] = len(ws["versions"])
    for v in ws["versions"]:
        require(version(ws["shelf"][v["name"]])==v["digest"],"version")
    for step in ws["history"]:
        result = step["observation"]
        if step["operation"]=="note" and "route" in result:
            info["route"] = result["route"]
        if step["operation"]=="enumerate":
            require(version(ws["shelf"][step["detail"]])==result["source"] and
                    any(t["result"]==result for t in tools),"detached computation")
            info.setdefault("scratch",[]).append(result["status"])
        if step["operation"]=="narrow":
            entry, = [t["result"] for t in tools if version(t["result"])==result["receipt"]]
            require(entry["input"]==step["detail"], "draft mismatch")
            if result["selection"]:
                chosen = entry["trials"][result["selection"]]
                require(chosen["passed"] and any(chosen["candidate"]==v["digest"]
                        and chosen["check"]==v["check"] for v in ws["versions"]), "local promotion")
            info["narrow"] = result["selection"]
    info["experiments"] = [{
        "parent":t["result"]["input"], "proposals":len(t["result"]["trials"]),
        "passed":[k for k,v in t["result"]["trials"].items() if v["passed"]]}
        for t in tools if t["device"]=="edit-experiments/1"]
    if arm=="pattern":
        previews = {}
        composed = set()
        for step in ws["history"]:
            detail,obs = step["detail"], step["observation"]
            if step["operation"]=="preview":
                raw = decode(archive.read(key+"/input.json"))
                require(obs["ref"]==version([version(raw),detail["input"],obs["observation"]])
                        and any(t["result"]==obs["observation"] for t in tools),"preview")
                previews[obs["ref"]] = detail["input"]
            if step["operation"]=="reduce":
                target = ws["observations"][obs["name"]]
                require(target["ref"]==obs["ref"] and target["data"]["program"]==
                        pattern.build(detail["input"],previews[detail["preview"]]), "working query")
                composed.add(obs["ref"])
        info["previews"] = len(previews)
        info["composed"] = [v["ref"] in composed for v in ws["bindings"].values()]


def study():
    pairs = {"e70x":("mirror","loom"),"e71":("wide","compose"),
             "e72":("prior","pattern"),"e73y":("loom","refit")}
    known = {"e70","e71x","e73","e73x"}
    phases = ["e70","e70x","e71","e71x","e72","e73","e73x","e73y"]
    out = reconcile(phases,known,pairs,inspect,{})
    out["matched"] = [
        compare(("e70","splice","repair"),("e73","pickup","repair")),
        compare(("e70x","loom","feature"),("e73x","refit","feature")),
        compare(("e73y","loom","task"),("e73y","refit","task"))]
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
