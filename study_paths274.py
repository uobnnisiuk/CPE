"""Descriptive comparison of published starts only. No policy selection or replay."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require
from cpe.studio.comparison import BRIEFING
from cpe.studio.components import commission
from study_flow270 import flow
from study_location263 import fingerprint
from study_outcome import receipts

MODES = ("unit", "alone", "reclaim", "pairwork", "retune")
ALL = ("direct1",) + MODES


def charge(calls):
    return dict(calls=len(calls), inference_ns=sum(c["elapsed_ns"] for c in calls),
                input_tokens=sum(c["response"]["input"] for c in calls),
                output_tokens=sum(c["response"]["output"] for c in calls))


def start(root, key, suffix, results, setup):
    order = decode(read(Path("examples", root.name, key+".json")))
    a, b = order["api"]
    require(len(a["tests"]) == 4 and order["linkage"] == "dag/1" and
            [t["args"] for t in a["tests"]] == [t["args"] for t in b["tests"]], "G1 changed")
    seed = {"a":71, "b":83}[suffix]
    row = dict(seed=seed, delivered=[], cost={}, roles=[a["name"], b["name"]])
    for mode in MODES:
        arm = "base"+mode+suffix
        record = results["arms"][arm][key]
        with ZipFile(root/(arm+".zip")) as z:
            objective = decode(z.read(key+"/runs/job/objective.json"))
        config = {k:objective[k] for k in ("installation","limits")}
        if not setup:
            setup.update(config)
        original, book, calls = receipts(root, arm, key)
        require(original == order and setup == config and objective["seed"] == seed and
                all(c["device"] == setup["installation"]["id"] and c["seed"] == seed+i and
                    c["maximum"] == (900 if c["node"] == "piece" else 1600)
                    for i,c in enumerate(calls)), "unmatched production")
        usage = record["usage"]
        cost = charge(calls)
        require(all(usage[k] == v for k,v in cost.items()), "inference cost")
        cost.update({k:usage[k] for k in ("tools","test_ns")})
        cost.update({k:record[k] for k in ("elapsed_ns","exam_ns")})
        row["cost"][mode] = cost
        grades = record["grades"]
        delivered = bool(record["file"])
        require(digest(book["current"].encode()) == grades["current"]["product"] and
                delivered == grades["current"]["passed"], "release mismatch")
        if delivered:
            row["delivered"].append(mode)
        if mode == "retune":
            path = flow(order, book, calls)
            roles = path["roles"]
            require([r["name"] for r in roles[:2]] == row["roles"], "unexpected opening")
            for r in roles:
                msg = commission(order, r["name"], BRIEFING if r["repeat"] else "")
                require(calls[r["slot"]-1]["message"] == msg, "different commission")
            row["pieces"] = [None if r["passed"] is None else len(r["passed"]) for r in roles]
            row["assembly"] = path["assembly"]
            row["retained_sources"] = sum(r["final"] for r in roles)
            row["routes"] = [r["route"] for r in path["routes"]]
            continue
        first = book["attempts"][0]
        require(first["plan"]["route"] == "direct" and first["calls"] == 1 and
                calls[0]["node"] == "draft", "direct first")
        prefix = (fingerprint(calls[0]), first["text"], first["screen"])
        if mode == "unit":
            shared = prefix
            row["cost"]["direct1"] = charge(calls[:1])
            screen = first["screen"]
            require(screen["checked"] in (0,8) and
                    all((t["result"] == "unobserved") == (screen["checked"] == 0)
                        for t in first["trace"]["conditions"]), "partial observation")
            row["first"] = screen["verdict"] if screen["checked"] else "unseen"
            row["first_verdict"] = screen["verdict"]
            if delivered and len(calls) == 1:
                row["delivered"].append("direct1")
        require(shared == prefix and grades["first"]["product"] == digest(first["text"].encode())
                and grades["first"]["passed"] == ("direct1" in row["delivered"])
                and ((delivered and len(calls) == 1) == ("direct1" in row["delivered"]))
                and (len(calls) != 1 or not delivered or book["current"] == first["text"]),
                "unmatched direct outcome")
    return row


def summary(rows):
    costs = {}
    for mode in ALL:
        total = Counter()
        for r in rows.values():
            total.update(r["cost"][mode])
        costs[mode] = dict(total)
    return dict(starts=len(rows), cost=costs,
                delivered={m:sum(m in r["delivered"] for r in rows.values()) for m in ALL})


def contrast(labels):
    # A per-order label means at least one of two starts delivered in that same arm.
    answer = {}
    for m in ALL[:-1]:
        names = ("neither", "control_only", "retune_only", "both")
        groups = {k:[] for k in names}
        for key, modes in labels.items():
            groups[names[2*("retune" in modes)+(m in modes)]].append(key)
        answer[m] = groups
    return answer


def study():
    rows, setup, missing, orders = {}, {}, {}, {}
    for n in range(251,274,2):
        root = Path("records","e"+str(n))
        results = decode(read(root/"results.json"))
        absent = [m for m in MODES if any("base"+m+s not in results["arms"] for s in "ab")]
        if absent:
            missing[root.name] = absent
            continue
        for mode in MODES:
            for s in "ab":
                arm = "base"+mode+s
                require(digest(read(root/(arm+".zip"))) == results["archives"][arm] and
                        set(results["arms"][arm]) == {"q1","q2"}, "archive")
        for key in ("q1","q2"):
            order = root.name+"-"+key
            orders[order] = set()
            for s in "ab":
                r = start(root,key,s,results,setup)
                rows[order+"-"+str(r["seed"])] = r
                orders[order].update(r["delivered"])
    labels = {k:r["delivered"] for k,r in rows.items()}
    def split(by):
        return {group:summary({k:r for k,r in rows.items() if by(k,r) == group})
                for group in sorted({by(k,r) for k,r in rows.items()})}
    def opening(key,r):
        two = r["pieces"][:2]
        return str(two.count(4))+"-full-"+str(two.count(None))+"-unseen"
    return dict(setup=setup,missing=missing,total=summary(rows),by_start=contrast(labels),
                by_order=contrast(orders),by_sample=split(lambda k,r:k.split("-")[1]),
                by_direct=split(lambda k,r:r["first"]),by_pieces=split(opening),runs=rows)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(study()))
