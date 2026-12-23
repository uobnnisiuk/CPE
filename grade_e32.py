"""Independent synthetic reviewer and post-seal grading for document orders.

Only the offline reviewer receives the list of approved alternatives. Final
grading reads the delivered text and ledger against the original order again,
without consulting the proposal ratings or importing the production system.
"""
from collections import Counter
from pathlib import Path
import json
import re
import sys
from zipfile import BadZipFile

ROOT = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from grade_papers import digest, inspect, parse, read, require, sealed


def _criteria(order, allowed):
    def text(value, size):
        require(type(value) is str and 0 < len(value) <= size and value.strip() == value
                and value.isprintable() and "<|" not in value and "```" not in value)

    require(type(order) is dict and order.keys() - {"pairs"} == {"title", "request", "sources", "sections"})
    text(order["title"], 100)
    text(order["request"], 240)
    questions, sources = order["sections"], order["sources"]
    require(type(questions) is list and type(sources) is list
            and 1 <= len(questions) <= 6 and len(questions) <= len(sources) <= 16)
    if "pairs" in order:
        pairs = order["pairs"]
        require(type(pairs) is list and len(pairs) == 2 and len(questions) == 4 and pairs[0] != pairs[1])
        for title in pairs:
            text(title, 60)
    for q in questions:
        require(type(q) is dict and q.keys() == {"heading", "question"})
        text(q["heading"], 60)
        text(q["question"], 140)
    for n, src in enumerate(sources, 1):
        require(type(src) is dict and src.keys() == {"id", "text", "origin"} and src["id"] == f"s{n}")
        text(src["origin"], 90)
        text(src["text"], 240)
    require(len({q["heading"] for q in questions}) == len(questions)
            and len({s["text"] for s in sources}) == len(sources))
    ids = {src["id"] for src in sources}
    _check_rows(allowed, ids, len(questions), len(ids))
    return ids


def _check_rows(rows, ids, count, limit):
    require(type(rows) is list and len(rows) == count)
    for choices in rows:
        require(type(choices) is list and 1 <= len(choices) <= limit
                and all(type(i) is str and i in ids for i in choices)
                and len(set(choices)) == len(choices))


def attest(order, offers, allowed, fixed=()):
    """Answer only the proposed candidates. The final product must also use distinct sources."""
    ids = _criteria(order, allowed)
    _check_rows(offers, ids, len(allowed), 3)
    return [[i in valid for i in row] for n, (row, valid) in enumerate(zip(offers, allowed, strict=True), 1)
            if f"q{n}" not in fixed]


def _one(path, source, allowed):
    manifest, files = sealed(path)
    order = parse(source)
    _criteria(order, allowed)
    require({"g1.json", "g2.json", "instance.json"} <= files.keys())
    summary = parse(files["summary.json"])
    require(summary["attachment"] == digest(source) == parse(files["g1.json"])["inputs"]["order"])
    status = summary["status"]
    require(status in ("Delivered", "Blocked", "Exhausted"))
    delivered = status == "Delivered"
    require(("candidate.zip" in files) == ("g3.json" in files)
            and all((name in files) == delivered for name in ("delivery.zip", "permit.json")))
    accepted, delivery = False, None
    if delivered:
        require({"candidate.zip", "evidence.json", "gate.json"} <= files.keys()
                and files["candidate.zip"] == files["delivery.zip"])
        delivery = digest(files["delivery.zip"])
        permit, gate, proof = (parse(files[f"{k}.json"]) for k in ("permit", "gate", "evidence"))
        require(permit["package"] == gate["package"] == proof["package"] == delivery
                and permit["gate"] == digest(files["gate.json"])
                and gate["evidence"] == digest(files["evidence.json"])
                and proof["g1"] == digest(files["g1.json"]) and proof["g3"] == digest(files["g3.json"]))
        try:
            accepted = all(inspect(files["delivery.zip"], order, allowed))
        except (BadZipFile, OSError, LookupError, TypeError, ValueError, RuntimeError):
            # A shipped but unreadable product still counts against yield.
            accepted = False
    return dict(status=status, accepted=accepted, escape=delivered and not accepted,
                manifest=manifest, delivery=delivery)


def grade(era, root, held):
    """Check one frozen cohort. Report outcomes but no criterion or row-level answer."""
    require(era in (32, 33))
    root, held = Path(root), Path(held)
    public = ROOT/f"examples/e{era}"
    inventory = read(public/"manifest.json")
    batch = parse(inventory)
    raw = read(held)
    require(batch.keys() == {"orders", "review"} and digest(raw) == batch["review"])
    review = parse(raw)
    cases = batch["orders"]
    require(type(cases) is list and cases and type(review) is dict)
    orders = {}
    for case in cases:
        key = case["key"]
        require(case.keys() == {"key", "sha256"} and re.fullmatch("[a-z][a-z0-9_-]{0,63}", key)
                and key not in orders)
        source = read(public/(key+".json"))
        require(digest(source) == case["sha256"])
        orders[key] = source

    def inventory_ok():
        require(root.is_dir() and not root.is_symlink()
                and review.keys() == orders.keys() == {p.name for p in root.iterdir() if p.is_dir()})
        for key in orders:
            runs = root/key/"runs"
            require(not (root/key).is_symlink() and runs.is_dir() and not runs.is_symlink())
            entries = {p.name for p in runs.iterdir()}
            require(entries in ({"job"}, {"prepare", "job"}))
            if "prepare" in entries:
                # Preparation is trace-verified separately. Only job may ship.
                prep = runs/"prepare"
                require(prep.is_dir() and not prep.is_symlink()
                        and {"permit.json", "delivery.zip"}.isdisjoint(p.name for p in prep.iterdir()))

    inventory_ok()
    scores = {k: _one(root/k/"runs/job", order, review[k]) for k, order in orders.items()}
    inventory_ok()
    require(read(held) == raw and read(public/"manifest.json") == inventory)
    for key, source in orders.items():
        require(read(public/(key+".json")) == source
                and sealed(root/key/"runs/job")[0] == scores[key]["manifest"])
    statuses = Counter(s["status"] for s in scores.values())
    accepted = sum(s["accepted"] for s in scores.values())
    shipped = statuses["Delivered"]
    return dict(era=era, orders=scores, totals=dict(orders=len(scores), delivered=shipped, accepted=accepted,
                escapes=shipped-accepted, failed=len(scores)-accepted, statuses=dict(statuses)))


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("usage: python3 -I -B grade_e32.py ERA ROOT HELD_JSON OUT_JSON")
    try:
        era = int(sys.argv[1])
        root, held, output = map(Path, sys.argv[2:])
        require(not output.is_symlink() and not output.exists())
        report = grade(era, root, held)
        with output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write("\n")
        print(json.dumps(report["totals"], sort_keys=True))
    except Exception:
        sys.exit("grading failed, check input versions, sealed evidence and new output path")
