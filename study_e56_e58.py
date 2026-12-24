"""Summarize historical campaign receipts after per-edition verification."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from study_freedom import summarize


def cycle():
    inputs = {"development":set(), "fresh":set()}
    blocks = {}
    total = dict(runs=0, calls=0, tools=0, input_tokens=0, output_tokens=0, wall_ns=0, cpu_ns=0)
    for era, group in (("e56","development"), ("e57","fresh"), ("e58x","development"), ("e58","fresh")):
        root = Path("records")/era
        data = summarize(root)
        require(data == decode(read(root/"comparison.json")), "resource report")
        for order in decode(read(Path("examples")/era/"manifest.json"))["orders"]:
            inputs[group].add(order["sha256"])
        rows = [r for orders in data["orders"].values() for r in orders.values()]
        costs = {k:sum(r["resources"][k] for r in rows) for k in total if k!="runs"}
        costs["runs"] = len(rows)
        blocks[era] = dict(group=group, delivered=sum(r["delivered"] for r in rows), **costs)
        for k in costs:
            total[k] += costs[k]
    return dict(costs=total, reused_in_followup=len(inputs["development"] & inputs["fresh"]),
                unique_inputs=len(inputs["development"] | inputs["fresh"]),
                fresh_inputs=len(inputs["fresh"]), campaigns=blocks)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(cycle()))
