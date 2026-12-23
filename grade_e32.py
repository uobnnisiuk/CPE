"""Independent synthetic reviewer and post-seal grading for document orders.

Only the offline reviewer receives the list of approved alternatives. Final
grading reads the delivered text and ledger against the original order again,
without consulting the proposal ratings or importing the production system.
"""
from collections import Counter
from io import BytesIO
from pathlib import Path
import json
import re
import sys
from zipfile import BadZipFile, ZipFile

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


COUNTS = ("questions", "primary_hits", "offer_hits", "duplicates", "delivered_hits")


def _pin(value):
    return digest((json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                              indent=2)+"\n").encode())


def _assignment(offers, allowed):
    """Independent minimum-rank matching. Retain the best prefix per used source set."""
    paths = {frozenset(): (0, ())}
    for row, valid in zip(offers, allowed, strict=True):
        following = {}
        for used, (cost, ranks) in paths.items():
            for i, candidate in enumerate(row):
                if candidate not in valid or candidate in used:
                    continue
                group = used | {candidate}
                path = cost+i, ranks+(i,)
                if group not in following or path < following[group]:
                    following[group] = path
        paths = following
    if paths:
        ranks = min(paths.values())[1]
        return [row[i] for row, i in zip(offers, ranks, strict=True)]
    return None


def _phase(files, phase, key, order, attachment):
    """Bind the two graph definitions, their instances and the ledger writes."""
    g1, g2, summary = (parse(files[n+".json"]) for n in ("g1", "g2", "summary"))
    require(g1["principal"] == "desk" and g1["ticket"] == key and g1["request"] == order["request"]
            and g1["products"] == ["brief.txt", "evidence.json"]
            and g1["conditions"] == ["distinct", "verbatim", "supported", "complete"]
            and g1["inputs"]["order"] == summary["attachment"] == attachment
            and g1["parent"] == digest(files["objective.json"])
            and g2["g1"] == digest(files["g1.json"])
            and parse(files["instance.json"])["g2"] == digest(files["g2.json"])
            and parse(files["decision.json"])["summary"] == digest(files["summary.json"]))
    if "g3.json" in files:
        require(parse(files["g3.json"])["g2"] == digest(files["g2.json"]))
    events = [parse(line) for line in files["events.jsonl"].splitlines()]
    writes = [(r["event"]+".json", r["details"]["sha256"]) for r in events
              if r["channel"] == "data" and r["to"] == "DB"]
    require(all(r["run"] == phase and r["seq"] == i for i, r in enumerate(events, 1))
            and len(writes) == len(dict(writes))
            and dict(writes) == {n: digest(b) for n, b in files.items() if n.endswith(".json")})
    return g1, g2, summary


def _release(files, order, allowed, g1, offers, receipt):
    """Inspect original source bytes, then bind the QA input and the exact authorized choice."""
    blob = files["delivery.zip"]
    supported = inspect(blob, order, allowed)
    with ZipFile(BytesIO(blob)) as package:
        products = {n: package.read(n).decode() for n in g1["products"]}
    require([r["id"] for r in parse(products["evidence.json"].encode())] == receipt["chosen"])
    hashes = {k: digest(v.encode()) for k, v in products.items()}
    attachment = dict(receipt=receipt, offers=offers, seal=receipt["seal"], principal=g1["principal"])
    contract = dict(kind="evidence", products=g1["products"], order=order, qualification=attachment)
    payload = dict(request=order["request"], files=order, products=products, contract=contract)
    proof = parse(files["evidence.json"])
    passed = dict(checked=g1["products"], errors=[], verdict="Pass")
    require(parse(files["g3.json"])["artifacts"] == hashes
            and _pin(hashes) == proof["target"] == parse(files["gate.json"])["target"]
            and proof["inspector"] == g1["inputs"]["inspector"]
            and proof["predicates"] == g1["inputs"]["properties.py"]
            and proof["methods"] == dict(properties="predicates-v1", verify="source-recomputation-v1")
            and proof["input"] == _pin(payload) and proof["equipment_input"] == _pin([payload])
            and proof["result"] == proof["properties"] == passed)
    return sum(supported)


def _fresh(root, key, source, allowed, meter):
    """E35/36. Evaluate even orders without a complete assignment, never emit row labels."""
    folder = root/key
    require(read(folder/"input.json") == source)
    checkpoint, prep = sealed(folder/"runs/prepare")
    manifest, files = sealed(folder/"runs/job")
    score = _one(folder/"runs/job", source, allowed)
    require(checkpoint == meter["checkpoint"] and manifest == meter["manifest"] == score["manifest"])
    order = parse(source)
    plan, graph, before = _phase(prep, "prepare", key, order, digest(source))
    g1, g2, after = _phase(files, "job", key, order, digest(source))
    inputs = {"prepare/"+k: digest(v) for k, v in prep.items()}
    inputs["prepare/manifest.json"] = checkpoint
    require(before["status"] == "AwaitingQA" and graph["fixed"] == {}
            and graph["missing"] == [f"q{i+1}" for i in range(len(allowed))]
            and not any(k.startswith("prepare/") for k in plan["inputs"])
            and g1["inputs"] == plan["inputs"] | inputs and g1["checkpoint"] == checkpoint
            and g1["review"] == meter["approval"] == digest(files["review.json"])
            and g2["gates"] == ["verify", "properties", "release"])
    offers = parse(prep["g3.json"])["offers"]
    marks = attest(order, offers, allowed)
    chosen = _assignment(offers, allowed)
    expected = dict(version=2, reviewer="examiner", seal=checkpoint,
                    decisions=sum(map(len, offers)), chosen=chosen)
    require(g1["review"] == _pin(expected) and after["assessments"] == expected["decisions"]
            and after["reused"] == 0 and meter["status"] == after["status"] ==
            ("Delivered" if chosen else "Blocked"))
    release = {"permit.json", "gate.json", "evidence.json", "delivery.zip", "candidate.zip"}
    require(release.isdisjoint(prep))
    hits = 0
    if chosen:
        require(g2["steps"]["join"]["fields"] == [
            {f"q{i}": s for i, s in enumerate(chosen, 1)}, "$order"])
        hits = _release(files, order, allowed, g1, offers, expected)
    else:
        require(g2["steps"] == {} and g2["schedule"] == []
                and (release | {"g3.json"}).isdisjoint(files))
    return dict(score, questions=len(offers), primary_hits=sum(v[0] for v in marks),
                offer_hits=sum(any(v) for v in marks),
                duplicates=len(offers)-len({row[0] for row in offers}), delivered_hits=hits)


def grade(era, root, held):
    """Check one frozen cohort. Report outcomes but no criterion or row-level answer."""
    require(era in (32, 33, 35, 36))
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
    if era in (35, 36):
        meters = {k: read(root/(k+".json")) for k in orders}
        scores = {k: _fresh(root, k, order, review[k], parse(meters[k])) for k, order in orders.items()}
    else:
        scores = {k: _one(root/k/"runs/job", order, review[k]) for k, order in orders.items()}
    inventory_ok()
    require(read(held) == raw and read(public/"manifest.json") == inventory)
    for key, source in orders.items():
        require(read(public/(key+".json")) == source
                and sealed(root/key/"runs/job")[0] == scores[key]["manifest"])
        if era in (35, 36):
            require(read(root/key/"input.json") == source and read(root/(key+".json")) == meters[key]
                    and sealed(root/key/"runs/prepare")[0] == parse(meters[key])["checkpoint"])
    statuses = Counter(s["status"] for s in scores.values())
    accepted = sum(s["accepted"] for s in scores.values())
    shipped = statuses["Delivered"]
    totals = dict(orders=len(scores), delivered=shipped, accepted=accepted,
                  escapes=shipped-accepted, failed=len(scores)-accepted, statuses=dict(statuses))
    if era in (35, 36):
        totals.update({k: sum(s[k] for s in scores.values()) for k in COUNTS})
    return dict(era=era, orders=scores, totals=totals)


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
