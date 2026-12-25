"""Count paired blind judgments once per packet, after the production audit.

Only acceptance is sealed. The axis hashes identify the separate diagnostic
files used here. Neither the diagnostics nor their agreement affect grades.
"""
import argparse
from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZipFile

from bench_playbook import label as valid_name
from cpe.plant import decode, digest, encode, read, require, version
from studio_evidence import candidates, decide, label, opinions


AXES = ("correct", "explanation", "coverage", "useful")


def checked_packets(root, report, packets, votes):
    """Bind every grade, including aliases of a trial, to the sealed display."""
    found = {}
    pins = report["criteria"]
    require(report["reviews"] == [version(v) for v in votes], "review revision")
    require(report["arms"] and report["arms"].keys() == report["archives"].keys(),
            "archive coverage")
    for mode, rows in report["arms"].items():
        require(valid_name(mode) and rows and all(map(valid_name, rows)), "campaign identifiers")
        blob = read(root/(mode+".zip"))
        require(digest(blob) == report["archives"][mode], "archive")
        with ZipFile(BytesIO(blob)) as archive:
            names = archive.namelist()
            require(len(names) == len(set(names)), "duplicate archive entry")
            roots = {name.partition("/")[0] for name in names}
            require(roots == rows.keys() | {k+".json" for k in rows}, "archive orders")
            require(len(rows)==len(pins), "review orders")
            for key, row in rows.items():
                raw = archive.read(key+"/input.json")
                order = decode(raw)
                ticket = decode(archive.read(key+".json"))
                job = key+"/runs/job/"
                manifest = archive.read(job+"manifest.json")
                work = archive.read(job+"g3.json")
                require(ticket["key"] == key and ticket["mode"] == mode and
                        ticket["attachment"] == digest(raw) and
                        ticket["manifest"] == row["manifest"] == digest(manifest) and
                        decode(manifest)["g3.json"] == digest(work), "job binding")
                items = candidates(decode(work)["material"],mode)
                require(items.keys() == row["grades"].keys(), "attempts")
                if order["kind"] in ("maintenance","library"):
                    require(key+".exam.json" in pins,"code exam")
                    continue
                require(key+".exam.md" in pins,"review exam")
                for slot, product in items.items():
                    code = label(key, raw, product, pins)
                    require(code in packets, "missing packet")
                    name = key+".exam.md"
                    rubric = packets[code]["rubric"].encode()
                    require(digest(rubric) == pins[name], "criterion revision")
                    grade = decide(order, key, product, {name: rubric}, pins, votes, raw, packets)
                    require(encode(grade) == encode(row["grades"][slot]), "grade mismatch")
                    found[code] = grade["product"]
    require(found.keys() == packets.keys(), "ungraded packet")
    return found


def summarize(root, private):
    packets = {}
    votes = opinions(private/"exam", display=packets)
    report = decode(read(root/"results.json"))
    found = checked_packets(root, report, packets, votes)
    axes = [decode(read(private/("axes-"+tag+".json"))) for tag in ("a", "b")]
    for batch in axes:
        require(type(batch) is dict and batch.keys() == packets.keys(), "axis coverage")
        for row in batch.values():
            require(type(row) is dict and row.keys() == set(AXES) and
                    all(type(v) is bool for v in row.values()), "invalid axis judgment")
    products = {}
    for code, product in found.items():
        require(product not in products, "ambiguous product")
        pairs = {axis: [batch[code][axis] for batch in axes] for axis in AXES}
        pairs["accept"] = [vote[code]["accept"] for vote in votes]
        products[product] = pairs
    agreement = {}
    for axis in (*AXES, "accept"):
        pairs = [row[axis] for row in products.values()]
        agreement[axis] = dict(agree=sum(a == b for a, b in pairs),
                               both_yes=sum(a and b for a, b in pairs),
                               both_no=sum(not (a or b) for a, b in pairs),
                               split=sum(a != b for a, b in pairs))
    return dict(n=len(products), products=products, agreement=agreement,
                reviews=report["reviews"], axes=[version(batch) for batch in axes])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path)
    parser.add_argument("private", type=Path)
    args = parser.parse_args()
    sys.stdout.buffer.write(encode(summarize(args.records, args.private)))
