"""Run alternating cold orders, then publish and audit a closed campaign without a model."""
import argparse
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
import re
import resource
from tempfile import TemporaryDirectory
from time import monotonic_ns, process_time_ns
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from cpe.plant import audit as seal, decode, digest, encode, read, require, save_new

PROTOCOL = "playbook-bench/1"
LEDGER = {"manifest.json", "events.jsonl", "objective.json", "g1.json", "g2.json", "g3.json",
          "instance.json", "evidence.json", "gate.json", "permit.json", "summary.json",
          "decision.json", "policy.json"}
USAGE = ("calls", "input_tokens", "output_tokens", "tools", "repairs", "reused",
         "plan_calls", "inference_ns", "test_ns", "intervention")
TIMES = ("production_ns", "verification_ns", "elapsed_ns", "cpu_ns")


def label(value):
    return type(value) is str and re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", value)


def cohort(source, modes):
    raw = read(source/"manifest.json")
    manifest = decode(raw)
    require(manifest.keys() == {"orders", "modes"} and manifest["modes"] == modes
            and type(manifest["orders"]) is list
            and 1 <= len(manifest["orders"]) <= 64, "cohort")
    orders = {}
    for row in manifest["orders"]:
        key = row["key"]
        require(row.keys() == {"key", "sha256"} and label(key) and key not in orders, "duplicate order")
        orders[key] = read(source/(key+".json"))
        require(digest(orders[key]) == row["sha256"], "changed order")
    return digest(raw), orders


def schedule(modes, orders):
    require(type(modes) is list and 1 <= len(modes) <= 16 and all(map(label, modes))
            and len(set(modes)) == len(modes), "arm list")
    return {(mode, key): i*len(modes)+j for i, key in enumerate(orders)
            for j, mode in enumerate(modes[::-1] if i % 2 else modes, 1)}


def cpu():
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return process_time_ns()+round((children.ru_utime+children.ru_stime)*10**9)


def run(source, root, modes):
    from cpe.playbook.runtime import produce, verify

    pin, orders = cohort(source, modes)
    sequence = schedule(modes, orders)
    root.mkdir(mode=0o700, parents=True)
    for mode in modes:
        (root/mode).mkdir(mode=0o700)
    for (mode, key), index in sequence.items():
        room = root/mode/key
        begin, ticks = monotonic_ns(), cpu()
        raw = read(source/(key+".json"))
        require(orders[key] == raw, "order drift")
        stats = produce(room, raw, mode)
        start = monotonic_ns()
        require(encode(verify(room, raw, mode)) == encode(stats), "live verification mismatch")
        end = monotonic_ns()
        meter = dict(sequence=index, mode=mode, key=key, cohort=pin, attachment=digest(raw),
                     production_ns=start-begin, verification_ns=end-start, elapsed_ns=end-begin,
                     cpu_ns=cpu()-ticks, manifest=digest(read(room/"runs/job/manifest.json")))
        save_new(root/mode/(key+".json"), encode(meter))
        print(index, mode, key, stats["status"], stats["calls"], meter["elapsed_ns"], flush=True)
    require(cohort(source, modes) == (pin, orders), "cohort drift")
    save_new(root/"campaign.json", encode(dict(protocol=PROTOCOL, cohort=pin, modes=modes)))


def members(root, orders):
    require(root.is_dir() and not root.is_symlink()
            and {p.name for p in root.iterdir()} == orders.keys() | {k+".json" for k in orders}, "arm scope")
    for key, raw in orders.items():
        room = root/key
        require(all(p.is_dir() and not p.is_symlink() for p in (room, room/"runs", room/"runs/job"))
                and {p.name for p in (room/"runs").iterdir()} == {"job"}
                and read(room/"input.json") == raw, "ledger scope")
        files = seal(room/"runs/job")
        require(files.keys() <= LEDGER-{"manifest.json"}, "unknown artifact")
        yield key+".json"
        yield key+"/input.json"
        for name in sorted(files.keys() | {"manifest.json"}):
            yield key+"/runs/job/"+name


def pack(root, orders):
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        for name in members(root, orders):
            z.writestr(ZipInfo(name), read(root/name), compress_type=ZIP_DEFLATED)
    return buf.getvalue()


def extract(blob, root, orders):
    names = {key+".json" for key in orders} | {key+"/input.json" for key in orders}
    names.update(key+"/runs/job/"+name for key in orders for name in LEDGER)
    require(len(blob) <= 32_000_000, "archive size")
    with ZipFile(BytesIO(blob)) as z:
        paths = set(z.namelist())
        require(not z.comment and len(paths) == len(z.namelist()) and paths <= names
                and sum(f.file_size for f in z.infolist()) <= 64_000_000, "archive contents")
        for f in z.infolist():
            require(f.filename == f.orig_filename and f.compress_type == ZIP_DEFLATED
                    and not f.extra and not f.comment and 0 < f.file_size <= 2_000_000, "archive entry")
            path = root/f.filename
            path.parent.mkdir(parents=True, exist_ok=True)
            save_new(path, z.read(f))
        require(set(members(root, orders)) == paths, "unexpected file")


def assess(root, mode, key, raw, index, pin, recorded=None):
    from cpe.playbook.runtime import verify
    from grade_playbook import evaluate

    room = root/key
    job = room/"runs/job"
    files = seal(job)
    meter = decode(read(root/(key+".json")))
    require(all(type(meter[k]) is int and meter[k] > 0 for k in TIMES)
            and meter["production_ns"] + meter["verification_ns"] == meter["elapsed_ns"]
            and encode(meter) == encode(dict(sequence=index, mode=mode, key=key, cohort=pin,
                    attachment=digest(raw), manifest=digest(read(job/"manifest.json")),
                    **{k: meter[k] for k in TIMES})), "meter drift")
    stats = verify(room, raw, mode)
    status = stats["status"]
    delivered = status == "Delivered"
    require(encode(stats) == read(job/"summary.json") and files == seal(job)
            and status in ("Delivered", "Blocked", "Exhausted")
            and ("policy.json" in files) == delivered and type(stats["first"]) is bool
            and (not stats["first"] or delivered) and type(stats["reason"]) is str
            and all(type(stats[k]) is int and stats[k] >= 0 for k in USAGE)
            and meter["production_ns"] >= stats["inference_ns"] + stats["test_ns"], "production record")
    grade, duration = "NotRun", 0
    if delivered:
        start = monotonic_ns()
        policy = read(job/"policy.json")
        require(digest(policy) == files["policy.json"], "policy changed")
        grade = "Pass" if evaluate(decode(raw), decode(policy)) else "Fail"
        duration = monotonic_ns()-start
    # Wall observations cannot be reproduced by replay. Re-evaluate the product and keep the receipt time.
    if recorded is not None:
        duration = recorded["grading_ns"]
    require(type(duration) is int and (duration > 0 if delivered else duration == 0), "grading time")
    return dict(**meter, status=status, reason=stats["reason"], first=stats["first"], delivered=delivered,
                accepted=grade == "Pass", escape=grade == "Fail", grade=grade, product=files.get("policy.json"),
                grading_ns=duration, **{k: stats[k] for k in USAGE})


def summarize(rows):
    total = {field: sum(r[field] for r in rows) for field in USAGE+TIMES+("grading_ns",)}
    total.update(orders=len(rows), statuses=dict(Counter(r["status"] for r in rows)),
                 delivered=sum(r["delivered"] for r in rows), accepted=sum(r["accepted"] for r in rows),
                 escapes=sum(r["escape"] for r in rows), first=sum(r["first"] for r in rows),
                 first_accepted=sum(r["first"] and r["accepted"] for r in rows),
                 repair_orders=sum(r["repairs"] > 0 for r in rows),
                 repair_accepted=sum(r["repairs"] > 0 and r["accepted"] for r in rows))
    total.update(tokens=total["input_tokens"]+total["output_tokens"],
                 good_per_hour=round(total["accepted"]*3.6e12/total["elapsed_ns"], 3))
    return total


def review(source, destination, root=None):
    archived = root is None
    header = decode(read(destination/"summary.json" if archived else root/"campaign.json"))
    modes = header["modes"]
    pin, orders = cohort(source, modes)
    sequence = schedule(modes, orders)
    report = dict(protocol=PROTOCOL, cohort=pin, modes=modes)
    if not archived:
        require(encode(header) == encode(report) and {p.name for p in root.iterdir()} ==
                set(modes) | {"campaign.json"}, "unfinished campaign")
    report["arms"] = {}
    archives = {}
    for mode in modes:
        file = destination/(mode+".zip")
        if archived:
            require(file.is_file() and not file.is_symlink() and file.stat().st_size <= 32_000_000,
                    "invalid archive")
            blob = file.read_bytes()
        else:
            blob = archives[file] = pack(root/mode, orders)
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            extract(blob, folder, orders)
            rows = {k: assess(folder, mode, k, raw, sequence[mode, k], pin,
                              header["arms"][mode]["orders"][k] if archived else None)
                    for k, raw in orders.items()}
        report["arms"][mode] = dict(archive=digest(blob), orders=rows, totals=summarize(rows.values()))
    require(cohort(source, modes) == (pin, orders), "changed cohort")
    if archived:
        require(encode(header) == encode(report) and {p.name for p in destination.glob("*.zip")} ==
                {k+".zip" for k in modes}, "report drift")
    else:
        destination.mkdir(parents=True, exist_ok=True)
        require(not list(destination.glob("*.zip")) and not (destination/"summary.json").exists(), "output exists")
        for path, blob in archives.items():
            with path.open("xb") as stream:
                stream.write(blob)
        save_new(destination/"summary.json", encode(report))
    print(json.dumps({arm: r["totals"] for arm, r in report["arms"].items()}, sort_keys=True), flush=True)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for cmd in ("run", "score", "audit"):
        entry = commands.add_parser(cmd)
        entry.add_argument("source", type=Path)
        if cmd != "audit":
            entry.add_argument("root", type=Path)
        if cmd == "run":
            entry.add_argument("modes", nargs="+")
        else:
            entry.add_argument("destination", type=Path)
    args = vars(parser.parse_args())
    (run if args.pop("command") == "run" else review)(**args)
