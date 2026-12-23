"""Read-only ceiling from E27–30. The primary is reader. No new inference or release.

A missing candidate contributes zero choices. A broken seal or malformed product
invalidates the diagnostic. Discordance is counted before reviewing correctness.
The oracle can combine only existing proposals at their original question, using
each source at most once. It is an upper bound, not observed production.
"""
import argparse
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
if __name__ == "__main__" and sys.flags.isolated:
    sys.path.insert(0, str(ROOT))
from grade_papers import digest, inspect, parse, read, require

ERAS = range(27, 31)


def archive(era, mode, sources, review, pin):
    path = ROOT/f"records/e{era}"/(mode+".zip")
    result = {}
    with ZipFile(BytesIO(read(path))) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) <= 200 and
                all(i.file_size <= 2_000_000 for i in z.infolist()))
        scores = parse(z.read("assessment.json"))
        info = parse(z.read("times.json"))
        require(info["mode"] == mode and info["era"] == era and
                scores.keys() == sources.keys() == info["orders"].keys())
        expected = {"assessment.json", "times.json"}
        for key, source in sources.items():
            folder = f"runs/{key}/"
            score = scores[key]
            manifest = z.read(folder+"manifest.json")
            require(score["manifest"] == digest(manifest) and score["order"] == digest(source))
            sealed = parse(manifest)
            expected.add(folder+"manifest.json")
            for name, sha in sealed.items():
                require(digest(z.read(folder+name)) == sha)
                expected.add(folder+name)
            g1 = parse(z.read(folder+"g1.json"))
            summary = parse(z.read(folder+"summary.json"))
            require({"g1.json", "summary.json"} <= sealed.keys() and
                    g1["review"] == dict(key=key, pin=pin, order=digest(source)) and
                    g1["inputs"]["order"] == summary["attachment"] == digest(source) and
                    summary["mode"] == mode and summary["status"] == score["status"])
            if "candidate.zip" not in sealed:
                require(not score["valid"] and not score["accepted"] and "delivery.zip" not in sealed)
                result[key] = None
                continue
            order = parse(source)
            payload = z.read(folder+"candidate.zip")
            checks = inspect(payload, order, review[key])
            require(score["valid"] and score["hits"] == sum(checks) and
                    score["accepted"] == all(checks) == ("delivery.zip" in sealed)
                    == (summary["status"] == "Delivered"))
            if score["accepted"]:
                require(score["delivery"] == sealed["delivery.zip"] == digest(payload))
            with ZipFile(BytesIO(payload)) as product:
                rows = parse(product.read("evidence.json"))
            result[key] = [row["id"] for row in rows]
        require(expected == set(names))
    return result


def possible(options):
    # Distinct-source matching over at most six sections and two choices each.
    seen = {frozenset()}
    for ids in options:
        seen = {used | {i} for used in seen for i in ids if i not in used}
    return bool(seen)


def diagnostic(era, held):
    base = ROOT/f"examples/e{era}"
    sources = {f.stem: read(f) for f in base.glob("*.json")}
    raw = read(held)
    review = parse(raw)
    commitments = dict(row.split() for row in read(base/"approvals.txt").decode().splitlines())
    require(sources and sources.keys() == review.keys() == commitments.keys())
    for key, source in sources.items():
        auth = dict(pin=digest(raw), key=key, order=digest(source))
        require(commitments[key] == digest((json.dumps(auth, indent=2, sort_keys=True)+"\n").encode()))
        order = parse(source)
        ids = {s["id"] for s in order["sources"]}
        require(len(ids) == len(order["sources"]) and type(review[key]) is list
                and 1 <= len(order["sections"]) == len(review[key]) <= 6
                and all(type(a) is list and 0 < len(a) == len(set(a)) and set(a) <= ids
                        for a in review[key]))
    reader, index = (archive(era, arm, sources, review, digest(raw)) for arm in ("reader", "index"))
    stats = Counter()
    for key, allowed in review.items():
        n = len(allowed)
        primary, alternate = reader[key], index[key]
        offered = [{row[i] for row in (primary, alternate) if row} for i in range(n)]
        eligible = [choices & set(a) for choices, a in zip(offered, allowed, strict=True)]
        hits = sum(primary is not None and primary[i] in ids for i, ids in enumerate(eligible))
        alt_hits = sum(alternate is not None and alternate[i] in ids for i, ids in enumerate(eligible))
        union = possible(eligible)
        covered = sum(bool(valid) for valid in eligible)
        stats.update(orders=1, slots=n, reader_missing=int(primary is None),
                     index_missing=int(alternate is None), reader_accepted=int(hits == n),
                     index_accepted=int(alt_hits == n), oracle_orders=int(union),
                     rescued=int(union and hits < n), requires_mix=int(union and max(hits, alt_hits) < n),
                     unresolved=int(not union), conflict_only=int(covered == n and not union),
                     reader_hits=hits, oracle_slot_hits=covered, extra_hits=covered-hits,
                     uncovered=n-covered, distinct_offers=sum(map(len, offered)),
                     discordant=sum(len(row) > 1 for row in offered))
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--held", nargs=4, type=Path, required=True, metavar="REVIEW",
                        help="four frozen review files, E27 through E30 in order")
    args = parser.parse_args()
    report = {f"E{era}": diagnostic(era, held) for era, held in zip(ERAS, args.held, strict=True)}
    total = Counter()
    for row in report.values():
        total.update(row)
    print(json.dumps(dict(**report, total=total), indent=2, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit("Diagnostic rejected. Check the archives, reference pins and source contracts.")
