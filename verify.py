"""Read-only verification of one Delivered run against independent inputs.

Use the matching checkout for training.json and inspector.py. Hashes establish
consistency, not authorship. Reused rows are verified here against the order
and gold. To audit the originating computation also verify the origin run.
"""
import hashlib
import json
from pathlib import Path
import re
import sys

EQUIPMENT = Path(__file__).resolve().parent / "cpe"
TEAMS = ("control", "quality", "release")
DEVICES = {"infer": "multinomial-nb-v1", "local": "margin-v1",
           "pack": "queue-v1", "inspect": "inspector-v1"}


def check(test, reason):
    if not test:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def version(obj):
    return digest((json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2,
                              allow_nan=False) + "\n").encode())


def load(raw):
    def distinct(pairs):
        obj = dict(pairs)
        check(len(obj) == len(pairs), "duplicate key")
        return obj
    return json.loads(raw.decode(), object_pairs_hook=distinct)


def reconstruct(order, gold):
    check(set(order) == {"batch", "tickets"} and re.fullmatch("[a-z][a-z0-9-]{0,31}",
                                                               order["batch"]), "batch")
    tickets = order["tickets"]
    check(1 <= len(tickets) <= 50 and len(tickets) == len(gold)
          and {t["id"] for t in tickets} == gold.keys(), "coverage")
    groups = {name: [] for name in TEAMS}
    for t in tickets:
        check(set(t) == {"id", "minutes", "title", "detail"}
              and re.fullmatch("[A-Z][0-9]{2}", t["id"])
              and type(t["minutes"]) is int and 1 <= t["minutes"] <= 480
              and all(s.strip() and len(s) <= 200 and s.isprintable()
                      for s in (t["title"], t["detail"])), "ticket")
        groups[gold[t["id"]]].append(t)
    queues = []
    for team, items in groups.items():
        items.sort(key=lambda item: (-item["minutes"], item["id"]))
        queues.append(dict(team=team, minutes=sum(t["minutes"] for t in items), tickets=items))
    return dict(batch=order["batch"], queues=queues)


def check_trace(events, docs, gold):
    instance, stats = docs["instance"], docs["summary"]
    rows, order = docs["g3"]["rows"], docs["g1"]["order"]
    target = version(docs["delivery"])
    checks = docs["evidence"]["checks"]
    phases = ["Generated", "StageAccepted", "Produced", "Inspected", "evidence",
              "gate", "ProductAccepted", "permit", "Permitted", "Delivered", "performance"]
    check([e["event"] for e in events if e["event"] in phases] == phases, "phase order")
    requests = [e for e in events if e["channel"] == "resource"]
    replies = [e for e in events if e["sender"] == "XRI"]
    check(len(requests) == len(replies) == stats["calls"] <= 256, "resource count")
    check(sum(e["event"] == "infer" for e in requests) == stats["inferences"], "inferences")
    local_results = []
    for i, (q, r) in enumerate(zip(requests, replies), 1):
        a, op = r["details"], q["event"]
        check(q["details"]["call"] == a["call"] == i and q["seq"] < r["seq"]
              and q["to"] == "XRI" and q["sender"] == r["to"]
              and r["channel"] == "observation" and r["event"] == op
              and a["device"] == DEVICES[op], f"XRI pair {i}")
        if op != "infer":
            check(r["to"] == ("QA" if op == "inspect" else "L1"), "device owner")
        if a["state"] != "ok":
            check(a["state"] == "unavailable" and r["to"] == "L1"
                  and op in ("infer", "local"), "unrecovered equipment")
        elif op == "infer":
            check(a["output"] == version(a["proposal"]), "inference output")

        elif op == "local":
            local_results.append((a["input"], a["output"]))
    check(local_results == [(version([e["details"]["proposal"]]), version(e["details"]["defect"]))
                            for e in events if e["event"] == "draft"], "local verdicts")
    check(sum(e["event"] == "pack" for e in replies) == 1, "pack count")
    inspection = [r for r in replies if r["event"] == "inspect"]
    check(len(inspection) == len(checks) > 0, "inspection count")
    request = [dict(order=order, product=docs["delivery"], gold=gold)]
    for event, result in zip(inspection, checks):
        a = event["details"]
        check(event["to"] == "QA" and a["input"] == version(request)
              and a["output"] == version(result), "inspection request or result")
    completed, puts, approvals = set(), set(), []
    for i, e in enumerate(events, 1):
        op, data = e["event"], e["details"]
        check(e["seq"] == i and e["run"] == instance["id"], "event sequence")
        if "sha256" in data:
            check(e["to"] == "DB" and op not in puts and data["sha256"] == version(docs[op]),
                  "DB event " + op)
            puts.add(op)
        if op in ("Generated", "StageAccepted", "Produced", "Inspected", "ProductAccepted", "Delivered"):
            check(data["target"] == target, "event target " + op)
        if op == "authorized":
            check(e["sender"] == "GOV" and e["channel"] == "governance", "authority")
            approvals.append(data["action"])
        if op == "draft":
            row = rows[data["node"]]
            prediction, ticket = data["proposal"], row["ticket"]
            prompts = (ticket["title"], ticket["title"] + " " + ticket["detail"])
            check(data["input"] == row["key"] and any(
                r["event"] == "infer" and r["to"] == "L1" and r["seq"] < i
                and r["details"].get("output") == version(prediction)
                and r["details"]["input"] in {version(["L1", text]) for text in prompts}
                for r in replies), "draft provenance")
            if data["defect"] is None:
                check(prediction == row["prediction"] and data["attempt"] == row["attempt"],
                      "accepted draft")
        if op in ("Accepted", "reuse"):
            node = data["node"]
            check(node not in completed and data["ref"] == version(rows[node])
                  and instance["nodes"][node] == ("Reused" if op == "reuse" else "Accepted"),
                  "row acceptance")
            completed.add(node)
        if op == "integrate":
            check(completed == rows.keys() and data["refs"] ==
                  [version(rows[t["id"]]) for t in order["tickets"]], "integration")
        if op == "pack" and e["sender"] == "XRI":
            check(data["input"] == version([order["batch"], [rows[t["id"]] for t in order["tickets"]]])
                  and data["output"] == target, "pack")
        if op == "Inspected":
            check(data["pass_all"] is True and inspection[-1]["seq"] < i, "inspection order")
        if op == "ProductAccepted":
            check(data == docs["gate"], "acceptance gate")
        if op == "Permitted":
            check(data["permit"] == version(docs["permit"]), "permit")
        if op == "performance":
            check(data == dict(stats, summary=version(stats)), "L4 observations")
    names = [e["event"] for e in events]
    check(names.count("integrate") == 1 and names.count("reuse") == stats["reused"]
          and names.count("WorkOrder") == stats["rework"] and names.count("Recovery") == stats["recoveries"]
          and names.count("draft") + names.count("equipment-error") == stats["attempts"], "metrics")
    check(puts == docs.keys() - {"delivery"} and completed == rows.keys(), "coverage of events")
    check([a for a in approvals if a in {"integrate", "accept", "authorize", "provide"}] ==
          ["integrate", "accept", "authorize", "provide"], "permissions")


def verify(root, order_path, gold_path):
    manifest = load((root / "manifest.json").read_bytes())
    paths = [p for p in root.iterdir() if p.name != "manifest.json"]
    check(all(p.is_file() and not p.is_symlink() for p in paths), "run files")
    raw = {p.name: p.read_bytes() for p in paths}
    check(manifest == {k: digest(b) for k, b in raw.items()}, "manifest")
    events = [load(line) for line in raw.pop("events.jsonl").splitlines()]
    docs = {Path(k).stem: load(b) for k, b in raw.items()}
    check({k + ".json": version(d) for k, d in docs.items()} ==
          {k: manifest[k] for k in raw}, "canonical bytes")
    order_bytes, gold_bytes = order_path.read_bytes(), gold_path.read_bytes()
    order, gold = load(order_bytes), load(gold_bytes)
    target = version(reconstruct(order, gold))
    inputs = dict(order=digest(order_bytes), gold=digest(gold_bytes),
                  model=digest((EQUIPMENT / "training.json").read_bytes()),
                  inspector=digest((EQUIPMENT / "inspector.py").read_bytes()))
    g1, g2, g3 = (docs[k] for k in ("g1", "g2", "g3"))
    check(g1["inputs"] == inputs and g1["parent"] == version(docs["objective"])
          and version(g1["order"]) == version(order), "G1 pins")
    check(g1["ac"] == dict(contract="queues-v1", known=2, margin=1, exact=True,
                           inspector=inputs["inspector"], oracle=inputs["gold"]), "contract")
    ids = [t["id"] for t in order["tickets"]]
    deps = {k: [] for k in ids}
    deps.update(pack=ids, inspect=["pack"])
    check(g2["g1"] == version(g1) and g2["deps"] == deps
          and g2["gates"] == ["local", "independent", "proof"]
          and 1 <= g2["recipe"]["attempts"] <= 2, "G2 plan")
    states = docs["instance"]["nodes"]
    check(docs["instance"]["g2"] == g3["g2"] == version(g2) and states.keys() == deps.keys()
          and states["pack"] == states["inspect"] == "Accepted", "G2 instance")
    rows = g3["rows"]
    check(rows.keys() == gold.keys() and g3["depends"] ==
          {k: version(v) for k, v in rows.items()}, "G3 dependencies")
    for ticket in order["tickets"]:
        key = ticket["id"]
        row = rows[key]
        prediction = row["prediction"]
        check(row["key"] == version([ticket, inputs["model"], g2["recipe"], "margin-v1"])
              and version(row["ticket"]) == version(ticket) and 1 <= row["attempt"] <= g2["recipe"]["attempts"]
              and prediction["label"] == row["team"] == gold[key]
              and prediction["known"] >= 2 and prediction["margin"] >= 1, "G3 row " + key)
        if states[key] == "Reused":
            check(key in docs["validity"]["eligible"] and docs["validity"]["parent"]
                  and row["origin"] != docs["instance"]["id"], "reuse")
        else:
            check(row["origin"] == docs["instance"]["id"], "row origin")
    check(target == version(g3["product"]) == manifest["delivery.json"], "reconstructed delivery")
    proof = docs["evidence"]
    check(proof["g1"] == version(g1) and proof["g3"] == version(g3)
          and proof["method"] == "inspector-v1" and proof["device"] == inputs["inspector"]
          and proof["oracle"] == inputs["gold"] and proof["target"] == target, "QA pins")
    check(proof["checks"] and all(version(c) == version(dict(checked=len(ids), errors=[], verdict="Pass"))
                                  for c in proof["checks"]), "QA verdict")
    check(docs["gate"] == dict(evidence=version(proof), target=target)
          and docs["permit"] == dict(gate=version(docs["gate"]), target=target), "release")
    stats = docs["summary"]
    check(stats["status"] == "Delivered" and docs["decision"]["summary"] == version(stats)
          and docs["decision"]["value"] == 1, "L4 decision")
    check_trace(events, docs, gold)
    return dict(run=docs["instance"]["id"], files=len(manifest), events=len(events),
                calls=stats["calls"], tickets=len(ids), delivery_sha256=target)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: python3 -I -B verify.py RUN_DIR ORDER_JSON GOLD_JSON")
    try:
        print(json.dumps(verify(*map(Path, sys.argv[1:])), sort_keys=True))
    except (OSError, ValueError, TypeError, LookupError, AttributeError, RecursionError) as exc:
        sys.exit(f"verification failed: {exc}")
