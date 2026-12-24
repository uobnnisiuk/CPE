"""Offline IMP. Run only after the corresponding frozen studio_evidence checks.
Write a proposal to stdout, never change an installation or call a model.
"""
from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.methods import SCHEMA, features
from study_freedom import summarize

BASE = ("e50", "e51", "e51x", "e52", "e53", "e54", "e54x", "e55", "e55x")
# A post-release concern is a restriction, not a retrospective grade change.
QUARANTINE = {("e55", "rebuild", "reply"): "records/e55/support.md"}


def extract(order, material, trace, first, delivered):
    ws = material["workspace"]
    stages = trace["stages"]
    checks = [x["check"]["verdict"] == "Pass" for x in ws["versions"]]
    decisions = ws.get("decisions", [])
    start = stages.index("draft")
    initial = next((d["method"] for d in decisions if d["state"]["phase"] == "create"), None)
    if not initial:
        initial = "split" if "design" in stages[:start] else "open" if start > 2 else "direct"
    yield "create", initial, bool(checks[0] and first), False
    phase = "inspect" if checks[0] else "repair"
    route = next((d["method"] for d in decisions if d["state"]["phase"] == phase), None)
    if not route:
        route = ("hold" if len(checks) == 1 else
                 "reset" if trace.get("clean") or "design" in stages[start:] else "edit")
    yield phase, route, delivered, any(a and not b for a,b in zip(checks, checks[1:]))


def harvest(eras):
    cases, sources = [], {}
    equipment = None
    for era in eras:
        root = Path("records")/era
        report = summarize(root)
        result = read(root/"results.json")
        sources[era] = digest(result)
        for mode, arm in decode(result)["arms"].items():
            if mode in ("agent", "room"):
                continue
            with ZipFile(BytesIO((root/(mode+".zip")).read_bytes())) as archive:
                for key, record in arm.items():
                    path = key+"/runs/job/"
                    def load(name):
                        return decode(archive.read(path+name+".json"))
                    objective = load("objective")
                    scope = version([objective["installation"], objective["limits"]])
                    equipment = equipment or scope
                    require(scope == equipment, "mixed equipment")
                    order = load("g1")["order"]
                    material = load("g3")["material"]
                    require(material and order == decode(archive.read(key+"/input.json")), "missing work")
                    trace = report["orders"][key][mode]
                    decision = (material.get("challenge") or {}).get("decision") or {}
                    trace["clean"] = (decision.get("action") == "RETHINK" or
                                      mode == "rebuild" and decision.get("action") == "PATCH")
                    alert = QUARANTINE.get((era, mode, key))
                    for phase, method, passed, lost in extract(order, material, trace, trace["first"], trace["delivered"]):
                        cases.append(dict(input=version(order), evidence=record["manifest"], era=era,
                            state=features(order, phase, material["workspace"]["history"]), method=method,
                            accepted=passed, regressed=lost, caution=digest(read(Path(alert))) if alert else None,
                            calls=trace["used"]["calls"], delivered=trace["delivered"]))
    return dict(schema=SCHEMA, equipment=equipment, sources=sources, cases=cases)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(harvest((*BASE, *sys.argv[1:]))))
