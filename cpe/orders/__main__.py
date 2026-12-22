"""Service adapter: a request string, policy, local attachment and caller-owned id."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
import zipfile

from ..plant import Halt, Plant, audit, decode, read, require
from .runtime import submit, verify


def review(plant, names):
    """Read-only IMP intake. Changing the catalog requires separate review and a release."""
    rows = []
    for name in names:
        path = plant.lookup(name)
        manifest = audit(path)
        summary = decode(read(path / "summary.json"))
        require("phase" in summary, "not an E2 order")
        phase = summary["phase"]
        proposal = {"intake": "review input adapter", "planning": "review capability gap",
                    "production": "review input quality and device",
                    "inspection": "review rejected output", "release": "review interlock",
                    "complete": "monitor"}[phase]
        rows.append(dict(id=name, summary=manifest["summary.json"], phase=phase,
                         status=summary["status"], proposal=proposal))
    return dict(observations=rows, automatic_changes=False)


def main():
    parser = argparse.ArgumentParser(prog="python3 -m cpe.orders")
    cmds = parser.add_subparsers(dest="command", required=True)
    for action in ("submit", "verify"):
        cmd = cmds.add_parser(action)
        cmd.add_argument("id")
        cmd.add_argument("--request", required=True)
        cmd.add_argument("--attachment", type=Path, required=True)
        if action == "submit":
            cmd.add_argument("--policy", default="auto")
    cmds.add_parser("review").add_argument("ids", nargs="+")
    a = parser.parse_args()
    plant = Plant()
    if a.command == "review":
        return review(plant, a.ids)
    if a.command == "verify":
        return verify(plant.lookup(a.id), a.attachment, a.request)
    stats = submit(plant, a.id, a.request, a.attachment, a.policy)
    result = dict(id=a.id, **stats)
    if stats["status"] == "Delivered":
        result["delivery"] = "delivery.zip"
        result["sha256"] = audit(plant.lookup(a.id))["delivery.zip"]
    return result


if __name__ == "__main__":
    try:
        response = main()
    except (Halt, OSError, ValueError, subprocess.SubprocessError, csv.Error,
            zipfile.BadZipFile, LookupError) as exc:
        response = dict(status="Blocked", reason=str(exc) if isinstance(exc, Halt)
                        else type(exc).__name__)
    print(json.dumps(response, ensure_ascii=False, sort_keys=True))
    sys.exit(2 if response.get("status") in ("Blocked", "Exhausted") else 0)
