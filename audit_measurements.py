"""Rebind archived observations, inputs, model programs, table bytes and writing contexts."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, read, require, version
from cpe.studio import packet, tables
from study_freedom import summarize


def linkage(archive, key):
    def load(name):
        return decode(archive.read(key+"/runs/job/"+name+".json"))
    events = [decode(x) for x in archive.read(key+"/runs/job/events.jsonl").splitlines()]
    order = load("g1")["order"]
    material = load("g3")["material"]
    require(order == decode(archive.read(key+"/input.json")), "attachment")
    programs, reports, observations = [], [], []
    for e in events:
        row = e["details"]
        if e["event"] == "Inference" and row["state"] == "ok":
            if row["node"] == "program":
                programs.append(row["message"].get("start", "")+row["response"]["text"].rstrip())
            if row["node"] == "report":
                reports.append(row)
        if e["event"] == "Tool" and row["device"].startswith("measure-"):
            observations.append(row)
    stats = dict(bytes=len(archive.read(key+"/input.json")), files=len(order["files"]),
                 records={k:len(t["rows"]) for k,t in tables.catalog(order).items()},
                 equipment=Counter(r["device"] for r in observations),
                 statuses=Counter(r["result"]["status"] for r in observations),
                 executions=sum(r["result"].get("executions",0) for r in observations),
                 unknown_executions=sum("executions" not in r["result"] for r in observations),
                 reports=[])
    if not material:
        return stats
    ws = material["workspace"]
    require(len(ws["observations"]) == len(programs) == len(observations), "measurement count")
    for i, (program, event) in enumerate(zip(programs, observations), 1):
        entry = ws["observations"]["m"+str(i)]
        data = entry["data"]
        op = data["method"]
        require(event["device"] == tables.DEVICES[op].identity
                and event["inputs"] == version([order, program])
                and entry == tables.record(order, op, program, data["hypothesis"], event["result"])
                and event["result"] == tables.run(order, op, program), "measurement replay")
    require(len(ws["bindings"]) == len(ws["versions"]) == len(reports), "report count")
    for i, call in enumerate(reports, 1):
        name = "v"+str(i)
        link = ws["bindings"][name]
        entry = ws["observations"][link["measurement"]]
        result = tables.retrieve(order, entry, link["ref"])
        raw = ws["shelf"][name]
        files = decode(raw.encode())
        report = files["report.txt"]
        require(raw == packet.make(report, result["columns"], result["rows"])
                and files["table.csv"] in call["message"]["text"]
                and version(report) == link["report"]
                and report.strip() == call["response"]["text"].strip(), "writer handoff")
        stats["reports"].append(dict(name=name, measure=link["measurement"],
                                     changed=result["changed_on_removal"],
                                     table=version(files["table.csv"]), words=len(report.split())))
    require(ws["shelf"]["v1"] == material["first"] and ws["shelf"][name] == material["current"], "version")
    return stats


def study(root):
    data = summarize(root)
    results = {}
    for mode in data["totals"]:
        with ZipFile(root/(mode+".zip")) as z:
            results[mode] = {key:linkage(z, key) for key in data["orders"]}
    return results


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]))))
