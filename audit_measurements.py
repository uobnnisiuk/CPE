"""Rebind archived observations, inputs, model programs, table bytes and writing contexts."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import Halt, decode, encode, require, version
from cpe.studio import field, packet, scope, tables
from cpe.studio.work import content
from study_freedom import summarize


def projections(order, observations):
    """Post hoc only. Are any rejected rows literal projections of complete sources?"""
    out = []
    for name, table in tables.catalog(order).items():
        for i, tool in enumerate(observations, 1):
            result = tool["result"]
            if result["status"] != "inconclusive" or len(table["rows"]) != len(result["rows"]):
                continue
            try:
                indices = [table["columns"].index(col) for col in result["columns"]]
            except ValueError:
                continue
            expected = Counter(tuple(str(r[j]) for j in indices) for r in table["rows"])
            actual = Counter(tuple(map(str,r)) for r in result["rows"])
            if actual == expected:
                out.append(dict(measure="m"+str(i),source=name,columns=result["columns"]))
    return out


def linkage(archive, key):
    def load(name):
        return decode(archive.read(key+"/runs/job/"+name+".json"))
    events = [decode(x) for x in archive.read(key+"/runs/job/events.jsonl").splitlines()]
    order = load("g1")["order"]
    material = load("g3")["material"]
    require(order == decode(archive.read(key+"/input.json")), "attachment")
    programs, reports, observations = [], [], []
    checks, handoffs, cards = [], [], []
    scoped = {}
    for e in events:
        row = e["details"]
        if e["event"] == "Inference" and row["state"] == "ok":
            if row["node"] == "scrutinize":
                try:
                    note = decode(row["response"]["text"].encode())
                    if type(note) is dict:
                        checks.extend((k,v) for k,v in note.items() if k in ("focus", "reason")
                                      and type(v) is str and len(v) >= 8)
                except (Halt, ValueError, RecursionError):
                    pass
            if row["node"] in ("program", "report"):
                for k,v in checks:
                    if v in row["message"]["text"]:
                        handoffs.append(dict(node=row["node"],field=k,number=row["number"]))
            if row["node"] == "program":
                if row["message"]["format"] == "json":
                    try:
                        goal, sql = scope.argument(row["response"]["text"])
                    except (Halt, ValueError, RecursionError):
                        programs.append(None)
                    else:
                        scoped[len(programs)+1] = goal
                        programs.append(sql)
                else:
                    programs.append(row["message"].get("start", "")+row["response"]["text"].rstrip())
            if row["node"] == "report":
                reports.append(row)
        if e["event"] == "Tool" and row["device"].startswith("measure-"):
            observations.append(row)
        if e["event"] == "Tool" and row["device"] == field.DEVICE.identity:
            cards.append(row["result"])
    stats = dict(bytes=len(archive.read(key+"/input.json")), files=len(order["files"]),
                 records={k:len(t["rows"]) for k,t in tables.catalog(order).items()},
                 equipment=Counter(r["device"] for r in observations),
                 statuses=Counter(r["result"]["status"] for r in observations),
                 executions=sum(r["result"].get("executions",0) for r in observations),
                 unknown_executions=sum("executions" not in r["result"] for r in observations),
                 relations=len(cards), review_text_matches=handoffs,
                 computed=sum(len(c["adjacent_differences"]) for r in cards for c in r["columns"]),
                 rendered=sum(max(0,len(field.handoff(r).splitlines())-2) for r in cards),
                 unmeasured_programs=len(programs)-len(observations),
                 unsaved_reports=len(reports)-len(material["workspace"]["versions"] if material else []),
                 direct_projections_rejected=projections(order, observations),
                 scoped_calls=sorted(scoped), reports=[])
    require(len(observations) <= len(programs), "missing program")
    for event, program in zip(observations, programs):
        op = event["device"].split("-")[1].split("/")[0]
        require(event["device"] == tables.DEVICES[op].identity
                and event["inputs"] == version([order, program])
                and event["result"] == tables.run(order, op, program), "measurement replay")
    if not material:
        return stats
    ws = material["workspace"]
    require(len(ws["observations"]) == len(observations), "measurement count")
    for i, (program, event) in enumerate(zip(programs, observations), 1):
        entry = ws["observations"]["m"+str(i)]
        data = entry["data"]
        op = data["method"]
        if i in scoped:
            require(op=="sql" and scoped[i]==data["hypothesis"],"changed tool argument")
        require(entry == tables.record(order, op, program, data["hypothesis"], event["result"]),
                "record binding")
    for card in cards:
        match = next(x for x in ws["observations"].values() if x["ref"] == card["parent"])
        require(card == field.relations(order, match, card["parent"]), "comparison binding")
    n = len(ws["bindings"])
    require(n == len(ws["versions"]) <= len(reports), "report count")
    for i, call in enumerate(reports[:n], 1):
        name = "v"+str(i)
        link = ws["bindings"][name]
        entry = ws["observations"][link["measurement"]]
        result = tables.retrieve(order, entry, link["ref"])
        raw = ws["shelf"][name]
        files = decode(raw.encode())
        report = files["report.txt"]
        reply = call["response"]["text"]
        if call["message"]["format"] == "json":
            reply = scope.paragraph(reply)
        require(raw == packet.make(report, result["columns"], result["rows"])
                and files["table.csv"] in call["message"]["text"]
                and version(report) == link["report"]
                and report == content(reply, order), "writer handoff")
        for card in cards:
            require(link["ref"] == card["parent"] and field.handoff(card) in call["message"]["text"],
                    "comparison not transferred")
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
