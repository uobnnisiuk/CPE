"""External assessment of four sealed orders, with no access to production modules."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import BadZipFile, ZipFile, ZIP_STORED

PUBLIC = Path(__file__).resolve().parent / "examples/e12"
REQUESTS = "9cced89428bf449e2ec24aa4d05169f29c783b4c6d52b3ed2fe631b7b0774485"
INPUTS = {
    "transit": "adc192557ac38a934c5b45237ecd12e83594d9f05ee1062e4bef2efe400beb80",
    "orchard": "fa29534ca94e057038cf28e419cee3c27bc8a7cbf8ee7be491c2da063c7a03bd",
    "journal": "056d8967d7ba37789c3c41bd66ba873517fc687015544f2270881e6b750ec75b",
    "stage": "fba2304232fc37d5e1ad0d54d65eb79a6657cbe5358e419b6c1aaea7bb22391c",
}
EXPECTED = {
    "transit": "d88f1684c2089011cb7c700368107cc84952ba24b9d1dc2354be8ebbd682aa76",
    "orchard": "795b339c4de8958e4ed6f8b372505fa10437692d8308e53b038e59478c43942f",
    "journal": "7cc686e1fc1971c7153d5d93b11d0ab198069cf89a30d9bbae2c9413bf800740",
    "stage": "42ba42ffcaac3dd5392f173c6d7110c0349dd6cbccdac6e3a5fb2c8bf133e402",
}


def require(ok):
    if not ok:
        raise ValueError("invalid assessment evidence")


def read(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 2_000_000)
    return path.read_bytes()


def digest(blob):
    return sha256(blob).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def load(blob):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs))
        return obj
    return json.loads(blob, object_pairs_hook=unique)


def inputs():
    raw = read(PUBLIC / "orders.json")
    require(digest(raw) == REQUESTS)
    orders = load(raw)
    require(list(orders) == list(INPUTS) == list(EXPECTED))
    for key, expected in INPUTS.items():
        require(digest(read(PUBLIC / (key + ".csv"))) == expected)
    return orders


ORDERS = inputs()


def sealed(path):
    require(path.is_dir() and not path.is_symlink())
    manifest = read(path / "manifest.json")
    pins = load(manifest)
    require({"summary.json", "decision.json", "events.jsonl", "instance.json"} <= pins.keys())
    require(set(pins) == {p.name for p in path.iterdir()} - {"manifest.json"})
    data = {k: read(path / k) for k in pins}
    require(all(digest(blob) == pins[k] for k, blob in data.items()))
    return digest(manifest), data


def product(blob):
    """A sealed but malformed delivery is an escape. Do not extract it."""
    try:
        with ZipFile(BytesIO(blob)) as archive:
            entries = archive.infolist()
            if len(entries) != 1:
                return None
            item = entries[0]
            if (item.orig_filename != "metrics.csv" or item.compress_type != ZIP_STORED
                    or item.file_size > 500_000 or item.flag_bits & 1):
                return None
            return digest(archive.read(item))
    except (BadZipFile, ValueError, EOFError, RuntimeError, NotImplementedError):
        return None


def grade(path):
    key = path.name
    stamp, data = sealed(path)
    summary = load(data["summary.json"])
    status = summary["status"]
    require(status in {"Delivered", "Blocked", "Exhausted"})
    require(load(data["decision.json"])["summary"] == digest(data["summary.json"]))
    require(load(data["instance.json"])["id"] == key)
    events = [load(row) for row in data["events.jsonl"].splitlines()]
    require(events and all(e["run"] == key and e["seq"] == i for i, e in enumerate(events, 1)))
    intake = events[0]
    require((intake["event"], intake["sender"], intake["to"]) == ("intake", "Owner", "L3"))
    require(intake["details"]["request"] == digest(encode(ORDERS[key]))
            and intake["details"]["attachment"] == INPUTS[key])
    delivered = status == "Delivered"
    require(("delivery.zip" in data) == delivered)
    shipments = [e["details"]["package"] for e in events if e["event"] == "Delivered"]
    artifact = None
    if delivered:
        blob = data["delivery.zip"]
        require(shipments == [digest(blob)] and summary["phase"] == "complete")
        g1, g2, g3, proof, gate, permit = [load(data[name+".json"]) for name in
                                           ("g1", "g2", "g3", "evidence", "gate", "permit")]
        require(g1["request"] == ORDERS[key] and g1["inputs"]["attachment"] == INPUTS[key])
        require(g2["g1"] == proof["g1"] == digest(data["g1.json"])
                and g3["g2"] == digest(data["g2.json"]) and proof["g3"] == digest(data["g3.json"]))
        require(proof["target"] == gate["target"] == digest(encode(g3["artifacts"])))
        require(proof["package"] == gate["package"] == permit["package"] == digest(blob))
        require(permit["gate"] == digest(data["gate.json"]) and gate["evidence"] == digest(data["evidence.json"]))
        for kind in ("result", "properties"):
            require(proof[kind] == dict(verdict="Pass", errors=[], checked=sorted(g3["artifacts"])))
        artifact = product(blob)
        if artifact is not None:
            require(g3["artifacts"] == {"metrics.csv": artifact})
    else:
        require(not shipments)
    accepted = delivered and artifact == EXPECTED[key]
    return dict(status=status, delivered=delivered, accepted=accepted,
                false_accept=delivered and not accepted, manifest=stamp, artifact=artifact)


def main(runs, output):
    require(not output.exists() and not output.is_symlink())
    require(all(p.is_dir() and not p.is_symlink() and not output.resolve().is_relative_to(p.resolve())
                for p in (runs, PUBLIC)))
    require(inputs() == ORDERS and {p.name for p in runs.iterdir()} == ORDERS.keys())
    records = {k: grade(runs / k) for k in ORDERS}
    for k, record in records.items():
        require(sealed(runs / k)[0] == record["manifest"])
    require(inputs() == ORDERS and {p.name for p in runs.iterdir()} == ORDERS.keys())
    with output.open("xb") as stream:
        stream.write(encode(records))
    return records


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python3 -I -B grade_e12.py RUNS OUT")
    main(*map(Path, sys.argv[1:]))
