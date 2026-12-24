"""Compare the complete common prefix including all attempts, prompts, tool I/O and seeds."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, read, require, version


def pull(archive, key):
    folder = key+"/runs/job/"
    rows = [decode(line) for line in archive.read(folder+"events.jsonl").splitlines()]
    events, extra = [], []
    current = events
    for event in rows:
        details = event["details"]
        if event["event"] == "Inference" and details["node"] == "reinterpret":
            current = extra
        if event["event"] in ("Inference", "Tool") and event["to"] != "QA":
            details.pop("elapsed_ns")
            current.append([event["event"], event["to"], details])
    return events, extra, decode(archive.read(folder+"g3.json"))["material"]


def attribution(root):
    report = decode(read(root/"results.json"))
    for mode, pin in report["archives"].items():
        require(digest(read(root/(mode+".zip"))) == pin, "campaign archive")
    a, b = report["arms"]["agent"], report["arms"]["reconcile"]
    require(a.keys() == b.keys(), "unpaired")
    table = {}
    with ZipFile(root/"agent.zip") as base, ZipFile(root/"reconcile.zip") as trial:
        for key in sorted(a):
            prefix, _, one = pull(base, key)
            observed, extra, two = pull(trial, key)
            branch = two and two["reconciliation"]
            same = bool(one and branch and one["current"] == branch["parent"])
            table[key] = dict(prefix=version(prefix), observed=version(observed), identical=prefix == observed,
                              parent_match=same, selection=branch["result"] if branch else None,
                              extra_calls=sum(t == "Inference" for t, _, _ in extra),
                              extra_tools=sum(t == "Tool" for t, _, _ in extra),
                              changed=bool(branch and branch["parent"] != two["current"]),
                              agent=bool(a[key]["file"]), reconcile=bool(b[key]["file"]))
    return table


if __name__ == "__main__":
    print(json.dumps(attribution(Path(sys.argv[1])), indent=2, sort_keys=True))
