"""Independent post-seal citation grading. No production or model imports."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from time import monotonic_ns
from zipfile import BadZipFile, ZIP_STORED, ZipFile

ROOT = Path(__file__).resolve().parent
PRODUCTS = {"brief.txt", "evidence.json"}


def require(condition):
    if not condition:
        raise ValueError("invalid independent assessment input")


def read(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 2_000_000)
    return path.read_bytes()


def digest(data):
    return sha256(data).hexdigest()


def parse(data):
    def unique(pairs):
        result = dict(pairs)
        require(len(pairs) == len(result))
        return result
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique)


def sealed(path):
    require(path.is_dir() and not path.is_symlink())
    raw = read(path/"manifest.json")
    manifest = parse(raw)
    require(type(manifest) is dict and "manifest.json" not in manifest
            and {"events.jsonl", "summary.json", "decision.json"} <= manifest.keys()
            and {p.name for p in path.iterdir()} == manifest.keys() | {"manifest.json"})
    files = {name: read(path/name) for name in manifest}
    require({k: digest(v) for k, v in files.items()} == manifest)
    return digest(raw), files


def inspect(blob, order, allowed):
    """Check the register against the source first. Then parse the brief independently."""
    with ZipFile(BytesIO(blob)) as package:
        members = package.infolist()
        require(len(members) == len(PRODUCTS) and {f.orig_filename for f in members} == PRODUCTS
                and not package.comment and all(f.compress_type == ZIP_STORED and not f.comment
                and f.file_size < 50_000 and f.filename == f.orig_filename for f in members))
        register = parse(package.read("evidence.json"))
        lines = package.read("brief.txt").decode("utf-8").split("\n")
    require(type(register) is list and len(register) == len(order["sections"])
            and lines[0] == order["title"] and lines[-1] == "")
    pairs = order.get("pairs", [])
    require(len(lines) == 2 + 5*len(register) + 2*len(pairs))
    cursor = 1
    sources = {s["id"]: s for s in order["sources"]}
    used, supported = set(), []
    for i, (q, ref) in enumerate(zip(order["sections"], register, strict=True)):
        source = sources[ref["id"]]
        require(ref["id"] not in used and ref == {**source, **q})
        used.add(ref["id"])
        if pairs and i % 2 == 0:
            require(lines[cursor:cursor+2] == ["", "◆ " + pairs[i//2]])
            cursor += 2
        blank, title, question, quotation, citation = lines[cursor:cursor+5]
        cursor += 5
        require(blank == "" and title == "【" + q["heading"] + "】" and question == q["question"]
                and quotation == "「" + source["text"] + "」"
                and citation == "出典　" + source["origin"] + " [" + ref["id"] + "]")
        supported.append(ref["id"] in allowed[i])
    return supported


def grade(run, source, allowed, pin, era):
    start = monotonic_ns()
    manifest, files = sealed(run)
    order = parse(source)
    ids = {s["id"] for s in order["sources"]}
    require(len(ids) == len(order["sources"]) and type(allowed) is list
            and len(allowed) == len(order["sections"]) > 0 and
            all(type(a) is list and len(set(a)) == len(a) > 0 and set(a) <= ids for a in allowed))
    if era == 29 or (era == 30 and "pairs" in order):
        require(type(order["pairs"]) is list and len(allowed) == 4 and len(order["pairs"]) == 2)
    else:
        require("pairs" not in order)
    summary = parse(files["summary.json"])
    require(summary["attachment"] == digest(source))
    if "g1.json" in files:
        g1 = parse(files["g1.json"])
        require(g1["inputs"]["order"] == digest(source)
                and g1["review"] == dict(pin=pin, key=run.name, order=digest(source)))
    require(("candidate.zip" in files) == ("g3.json" in files))
    if "candidate.zip" in files:
        require("g1.json" in files)
    status = summary["status"]
    delivered = status == "Delivered"
    require(status in ("Delivered", "Blocked", "Exhausted") and
            all((k in files) == delivered for k in ("delivery.zip", "permit.json", "gate.json")))
    delivery = None
    if delivered:
        require(files["delivery.zip"] == files["candidate.zip"])
        delivery = digest(files["delivery.zip"])
        require(parse(files["permit.json"])["package"] == parse(files["gate.json"])["package"] == delivery
                and parse(files["permit.json"])["gate"] == digest(files["gate.json"])
                and parse(files["gate.json"])["evidence"] == digest(files["evidence.json"]))
    supported, valid = [], False
    if "candidate.zip" in files:
        try:
            supported = inspect(files["candidate.zip"], order, allowed)
            valid = True
        except (BadZipFile, OSError, LookupError, TypeError, ValueError, RuntimeError):
            supported = [False]*len(allowed)
    accepted = delivered and valid and all(supported)
    return dict(manifest=manifest, order=digest(source), delivery=delivery, status=status,
                accepted=accepted, valid=valid, supported=supported, escape=delivered and not accepted,
                elapsed_ns=monotonic_ns()-start)


def main(era, runs, held, pin, output):
    require(era in (27, 28, 29, 30))
    public = ROOT/f"examples/e{era}"
    require(not output.exists() and not output.is_symlink()
            and all(p.is_dir() and not p.is_symlink() and not output.resolve().is_relative_to(p.resolve())
                    for p in (runs, public)))
    raw = read(held)
    require(digest(raw) == pin)
    review = parse(raw)
    sources = {p.stem: read(p) for p in public.glob("*.json")}
    require(sources and sources.keys() == review.keys() == {p.name for p in runs.iterdir()})
    scores = {k: grade(runs/k, source, review[k], pin, era) for k, source in sorted(sources.items())}
    require(read(held) == raw and {p.name for p in runs.iterdir()} == scores.keys()
            and {p.stem: read(p) for p in public.glob("*.json")} == sources
            and all(sealed(runs/k)[0] == score["manifest"] for k, score in scores.items()))
    with output.open("x", encoding="utf-8") as stream:
        json.dump(scores, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print("graded", len(scores), "accepted", sum(s["accepted"] for s in scores.values()))


if __name__ == "__main__":
    if len(sys.argv) != 6:
        sys.exit("usage: python3 -I -B grade_papers.py ERA RUNS HELD_JSON PIN OUT_JSON")
    try:
        main(int(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], Path(sys.argv[5]))
    except Exception:
        sys.exit("grading failed, check frozen inputs, sealed inventory and new output path")
