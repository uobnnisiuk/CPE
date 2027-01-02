"""Reconstruct the binding. An unaccepted recommendation never picks a suite partition."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require
from cpe.studio import scope, tables
from study_outcome import receipts
from study_writer287 import study


def comparison():
    summary = study(("e287", "e288"))
    root = Path("records/e288")
    result = decode(read(root/"results.json"))["arms"]["measures"]["q1"]
    order, book, calls = receipts(root, "measures", "q1")
    summary["inspection"] = None
    if book:
        ws = book["workspace"]
        binding = ws["bindings"][ws["versions"][0]["name"]]
        table = tables.retrieve(order, ws["observations"][binding["measurement"]], binding["ref"])
        facts = scope.comparisons(table)
        if facts:
            raw = next(c for c in calls if c["node"]=="report")["response"]["text"]
            key = decode(raw.encode())["choice"]
            report = scope.decide("", facts, lambda *args: raw)
            first = decode(book["first"].encode())["report.txt"]
            require(report.strip()==first.strip(), "interpretation changed")
            summary["binding"] = dict(key=key, comparison=facts[key], retained=book["first"]==book["current"])
            if result["file"] and book["first"]==book["current"]:
                payload = read(root/"products/measures/q1/runs/dispatch/packet.json")
                require(result["file"]=="packet.json" and payload==book["current"].encode() and
                        digest(payload)==result["grades"]["current"]["product"] and
                        result["grades"]["current"]["passed"] and key in ("0","1","2","3"),
                        "missing or changed delivery")
                summary["inspection"] = dict(part=int(key), packet=digest(payload))
    return summary


def check_use(summary):
    # The test clock is not reproducible. Check what was measured and why.
    root = Path("records/e288")
    observation = decode(read(root/"profile.json"))
    target = summary["inspection"]
    require(target and observation["inspection"] == target, "wrong inspection")
    count = observation["tests"]
    partition = f"Part {target['part']} of 0 through 3 {count} tests"
    require(observation["interpreter"].startswith("3.12.") and
            partition in read(root/"python312.txt").decode().splitlines(), "partition changed")
    rows = observation["modules"]
    require(rows and all(k.startswith("test_") and type(v["ns"]) is int and v["ns"]>0 and
                         type(v["tests"]) is int and v["tests"]>0 for k,v in rows.items()) and
            sum(r["tests"] for r in rows.values())==count and
            sum(r["ns"] for r in rows.values())<=observation["total_ns"], "invalid module timings")


if __name__=="__main__":
    summary = comparison()
    if sys.argv[1:]==["--check-use"]:
        check_use(summary)
    sys.stdout.buffer.write(encode(summary))
