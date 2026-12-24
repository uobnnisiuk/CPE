"""Offline IMP. Emit operating evidence, never source data, solutions or approval."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from study_freedom import summarize


def extract(era):
    root = Path("records", era)
    study = summarize(root)
    events, equipment = [], set()
    for mode in study["totals"]:
        with ZipFile(root/(mode+".zip")) as z:
            for key, group in study["orders"].items():
                run = group[mode]
                prefix = key+"/runs/job/"
                order = decode(z.read(key+"/input.json"))
                goal = decode(z.read(prefix+"objective.json"))
                equipment.add(version([goal["installation"],goal["limits"]]))
                material = decode(z.read(prefix+"g3.json"))["material"]
                chosen = None
                if material:
                    ws = material["workspace"]
                    link = ws["bindings"][ws["versions"][-1]["name"]]
                    chosen = ws["observations"][link["measurement"]]["data"]["method"]
                attempts = Counter()
                for line in z.read(prefix+"events.jsonl").splitlines():
                    event = decode(line)
                    r = event["details"]
                    if event["event"] == "Tool" and r["device"].startswith("measure-"):
                        attempts[(r["device"], r["result"]["status"])] += 1
                for dev in sorted(set(d for d, _ in attempts)):
                    method = dev.partition("-")[2].partition("/")[0]
                    events.append(dict(input=version(order), csv=sum(k.endswith(".csv") for k in order["files"]),
                                       mode=mode, method=method, device=dev,
                                       receipt=digest(z.read(prefix+"manifest.json")),
                                       signals={s:v for (d,s),v in attempts.items() if d==dev},
                                       selected=chosen==method, delivered=run["delivered"]))
    require(len(equipment)==1, "equipment changed")
    return dict(schema="measurement.history/1", equipment=equipment.pop(), origin=era,
                outcome=digest(read(root/"results.json")), events=events)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(extract("e59")))
