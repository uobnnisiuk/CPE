"""Post-production diagnostic only. Keep production, grading and exploratory contrasts separate."""
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from cpe.plant import Halt, decode, encode, require, version
from cpe.studio import scope, tables
from study_freedom import summarize


def inspect(archive, key):
    order = decode(archive.read(key+"/input.json"))
    events = archive.read(key+"/runs/job/events.jsonl").splitlines()
    catalog = tables.catalog(order)
    out = []
    pending = measured = None
    for event in map(decode, events):
        d = event["details"]
        if event["event"] == "Inference" and d["node"] == "program":
            pending = measured = None
            if d["message"]["format"] == "json" and d["state"] == "ok":
                try:
                    _, pending = scope.argument(d["response"]["text"])
                except (Halt, ValueError, RecursionError):
                    continue
        if event["event"] == "Tool" and d["device"] == tables.DEVICES["sql"].identity and pending:
            sql, pending = pending, None
            live = d["result"]
            require(d["inputs"] == version([order, sql]), "unbound sql")
            measured = dict(program=version(sql), result=version(live), status=live["status"])
            out.append(measured)
            if live["status"] != "sensitive":
                continue
            measured["rows"] = len(live["rows"])
            if "sources" in catalog and live["columns"] == ["filename", "title"]:
                full = [r[:2] for r in catalog["sources"]["rows"]]
                measured["matches_full_inventory"] = sorted(live["rows"]) == sorted(full)
            # Textual probe restricted to the observed trailing clause. Never propose
            # this as a production rewrite: some orders genuinely want a single row.
            probe = re.sub(r"(?i)\s+LIMIT\s+1\s*;?\s*\Z", "", sql)
            if probe != sql:
                result = tables.run(order, "sql", probe)
                measured["exploratory_only"] = dict(
                    program=version(probe), result=version(result), status=result["status"],
                    executions=result.get("executions"), rows=len(result.get("rows", [])),
                    same_first=result.get("rows", [])[:1]==live["rows"][:1])
        if event["event"] == "Inference" and d["node"] == "scrutinize" and measured is not None:
            try:
                measured["model_advice"] = decode(d["response"]["text"].encode())["action"]
            except (Halt, ValueError, KeyError, TypeError, RecursionError):
                measured["model_advice"] = "unknown"
    return out


def audit():
    study = {}
    for era in ("e62x", "e62"):
        root = Path("records", era)
        with ZipFile(root/"lens.zip") as archive:
            study[era] = {key:inspect(archive, key) for key in summarize(root)["orders"]}
    return study


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(audit()))
