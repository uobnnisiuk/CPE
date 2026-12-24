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

BASE = ("e50", "e51", "e51x", "e52", "e53", "e54", "e54x", "e55", "e55x", "e56")
# A post-release concern is a restriction, not a retrospective grade change.
QUARANTINE = {("e55", "rebuild", "reply"): "records/e55/support.md"}


def enacted(decision):
    # An omitted/invalid note cannot have been an input to the writer.
    if decision.get("trials"):
        return "assay" if any(t["values"] is not None for t in decision["trials"]) else "unmeasured"
    roles = [x["role"] for x in decision["notes"] if x["name"]]
    if not roles:
        return "direct" if decision["state"]["phase"] == "create" else "edit"
    if roles == ["design", "alternative"]:
        return "paired"
    if roles == ["design"]:
        return "split"
    return "+".join(roles)


def extract(material, trace, first, delivered):
    ws = material["workspace"]
    stages = trace["stages"]
    checks = [x["check"]["verdict"] == "Pass" for x in ws["versions"]]
    decisions = ws.get("decisions", [])
    start = stages.index("draft")
    initial = next((enacted(d) for d in decisions if d["state"]["phase"] == "create"), None)
    if not initial:
        initial = "split" if "design" in stages[:start] else "open" if start > 2 else "direct"
    yield "create", initial, bool(checks[0] and first), False
    phase = "inspect" if checks[0] else "repair"
    proposal = next((d for d in decisions if d["state"]["phase"] == phase), None)
    if len(checks) == 1:
        route = "hold"
    elif phase == "repair" and proposal:
        route = enacted(proposal)
    elif trace.get("clean") or "design" in stages[start:]:
        route = "reset"
    else:
        route = "edit"
    yield phase, route, delivered, any(a and not b for a,b in zip(checks, checks[1:]))


def harvest(eras):
    cases, sources, missing = [], {}, []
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
                    require(order == decode(archive.read(key+"/input.json")), "missing work")
                    if not material:
                        missing.append(dict(input=version(order), evidence=record["manifest"], era=era))
                        continue
                    trace = report["orders"][key][mode]
                    decision = (material.get("challenge") or {}).get("decision") or {}
                    trace["clean"] = (decision.get("action") == "RETHINK" or
                                      decision.get("action") == "PATCH" and (mode == "rebuild" or
                                      any(d["state"]["phase"] == "inspect" and d["view"] == "fresh"
                                          for d in material["workspace"].get("decisions", []))))
                    alert = QUARANTINE.get((era, mode, key))
                    for phase, method, passed, lost in extract(material, trace, trace["first"], trace["delivered"]):
                        cases.append(dict(input=version(order), evidence=record["manifest"], era=era,
                            state=features(order, phase, material["workspace"]["history"]), method=method,
                            accepted=passed, regressed=lost, caution=digest(read(Path(alert))) if alert else None,
                            calls=trace["used"]["calls"], delivered=trace["delivered"]))
    return dict(schema=SCHEMA, equipment=equipment, sources=sources, cases=cases, missing=missing)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(harvest((*BASE, *sys.argv[1:]))))
