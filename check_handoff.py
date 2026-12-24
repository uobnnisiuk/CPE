"""Observe the actual split between analysis and writing after full studio verification."""
from pathlib import Path
from zipfile import ZipFile
import json

from cpe.plant import require
from cpe.studio import instruments


def job(era, mode, key):
    with ZipFile(Path("records", era, mode+".zip")) as z:
        order = json.loads(z.read(key+"/input.json"))
        root = key+"/runs/job/"
        events = map(json.loads, z.read(root+"events.jsonl").splitlines())
        calls = [e["details"] for e in events if e["event"] == "Inference"]
        result = json.loads(z.read(root+"g3.json"))["material"]
        return order, calls, result


def intervention(order, calls):
    positions = [i for i, c in enumerate(calls) if c["node"] == "design"]
    if not positions:
        return None
    require(len(positions) == 1, "handoff count")
    i = positions[0]
    reader = calls[i]
    analysis = reader["message"]["text"]
    receipt = dict(call=i+1, duration_ns=reader["elapsed_ns"], input=reader.get("count"),
                   output=reader.get("response", {}).get("output"), writing=False)
    require(order["request"] in analysis and all(v in analysis for v in order["files"].values()),
            "reader coverage")
    if i+1 < len(calls):
        proposal = reader["response"]["text"].strip()
        writing = calls[i+1]["message"]["text"]
        require(proposal and proposal in writing and order["request"] in writing, "no advice")
        require(all(text in writing for k, text in order["files"].items() if k != "module.py"),
                "source omission")
        receipt.update(writing=True, next_call=calls[i+1]["node"])
        if "module.py" in order["files"]:
            sig = instruments.signature(order)
            header = "def "+sig["name"]+"("+sig["args"][0]+"):"
            require(header in writing and instruments.compact(order["examples"]) in writing, "interface")
            receipt["original_module_in_writer"] = order["files"]["module.py"].strip() in writing
    return receipt


def attempts(ws):
    # Metric only. Identical source sent with another expectation may yield
    # a different diagnostic. Neither a changed error nor a match proves progress.
    seen = {}
    repeated = changed = 0
    for row in ws["history"]:
        if row["operation"] not in ("test", "experiment", "compare", "read", "search"):
            continue
        key = (row["operation"], row["detail"]["input"])
        if key in seen:
            repeated += 1
            changed += seen[key] != row["observation"]
        seen[key] = row["observation"]
    return dict(distinct_inputs=len(seen), resubmissions=repeated, changed_observations=changed)


def report():
    old_order, old_calls, _ = job("e50", "supervised", "dev")
    new_order, new_calls, _ = job("e51", "supervised", "dev")
    require(old_order == new_order, "anchor inputs")
    def signature(calls):
        return [(c["message"], c["seed"], c["response"]) for c in calls]

    rows = {}
    manifest = json.loads(Path("examples/e51/manifest.json").read_bytes())
    for item in manifest["orders"]:
        k = item["key"]
        for mode in manifest["modes"]:
            order, calls, data = job("e51", mode, k)
            ws = data["workspace"] if data else None
            source = order["files"].get("module.py")
            copies = [v["name"] for v in ws["versions"]
                      if ws["shelf"][v["name"]].strip() == source.strip()] if source and ws else None
            rows.setdefault(k, {})[mode] = dict(handoff=intervention(order, calls),
                copies=copies, tools=attempts(ws) if ws else None,
                public=[v["check"]["verdict"] for v in ws["versions"]] if ws else [])
    # Supplement was scheduled after the main experiment. Compare traces rather
    # than assuming that a common seed or equally named tools imply equality.
    control = json.loads(Path("records/e51x/results.json").read_bytes())
    primary = json.loads(Path("records/e51/results.json").read_bytes())
    pins = control["criteria"]
    require(len(pins) == 2 and pins.items() <= primary["criteria"].items(), "changed criteria")
    pairs = {}
    for key in sorted(control["arms"]["wide"]):
        baseline, ordinary, _ = job("e51x", "wide", key)
        subject, candidate, _ = job("e51", "recast", key)
        require(subject == baseline, "changed order")
        count = 0
        for a, b in zip(signature(ordinary), signature(candidate)):
            if a != b:
                break
            count += 1
        pairs[key] = count
    return dict(wide_recast_matched_prefix=pairs, anchor_calls=len(old_calls),
                anchor_identical=signature(old_calls) == signature(new_calls),
                orders=rows)


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
