"""Reproduce only the post-confirmation study in its pinned controller."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from audit_e10 import DEST, exposure, files, freeze, llama, public_grade, replay_run, rescore, untimed, unpack
from cpe.plant import decode, encode, read, require, save_new, version
from results_e9 import measure_orders
import grade_e10
import grade_series_e10 as subset

REVISION = "a29591197d78c6942bf5b55171bdb3f6a4eb36c5"


def measure(folder):
    with ZipFile(DEST/"traces.zip") as archive:
        scores = decode(archive.read("main-literal/grade.json"))
    hashes = {k:v["private_hash"] for k, v in scores.items()}
    require(version(hashes) == grade_e10.PINS, "exam version")
    require({k for k,v in scores.items() if not v["accepted"]} == set(subset.TASKS), "failed jobs")
    pins = version({k: hashes[k] for k in subset.TASKS})
    return measure_orders(folder, ("q40", "series"), subset.TASKS, grade_e10.PUBLIC, pins,
                          grade_e10.PUBLIC_HASHES, 24)


def pack(folder):
    data = measure(folder)
    save_new(DEST/"series.json", encode(data))
    with ZipFile(DEST/"series.zip", "x", compression=ZIP_DEFLATED) as archive:
        for key in ("installation.json", "time.jsonl", "grade.json"):
            archive.writestr(key, read(folder/key))
        for task in subset.TASKS:
            path = folder/"runs"/task
            ledger = decode(read(path/"manifest.json"))
            for name in sorted(set(ledger) | {"manifest.json"}):
                archive.writestr("runs/"+task+"/"+name, read(path/name))
            if data["runs"][task]["accepted"]:
                save_new(DEST/("reordered-"+task+".zip"), read(path/"delivery.zip"))


def replay(root, held):
    folder = root/"followup"
    unpack(DEST/"series.zip", folder)
    data = measure(folder)
    require(read(DEST/"series.json") == encode(data), "aggregate drift")
    if held:
        rescore(folder, subset, held)
    line = freeze(root, REVISION)
    worker = freeze(root, grade_e10.BASE).worker
    grades = decode(read(folder/"grade.json"))
    setting = decode(read(folder/"installation.json"))
    require(setting["revision"] == REVISION, "exploration controller")
    profile = llama.approved(setting["profile"])
    pins = {}
    for task in subset.TASKS:
        path = folder/"runs"/task
        source = grade_e10.PUBLIC/(task+".json")
        old = files(path)
        public_grade(worker, True, source, old, grades[task], pins)
        events = list(map(decode, old["events.jsonl"].splitlines()))
        stats = decode(old["summary.json"])
        calls, _ = exposure(events, stats, {}, 71, profile=profile)
        fresh = replay_run(line.runtime, line.plant, task, source, profile, calls, "series",
                           data["runs"][task]["elapsed_ns"], stats)
        require(untimed(fresh) == untimed(old), "series control")
        if grades[task]["delivered"]:
            line.verify(path, source, decode(read(source))["request"])
        product = DEST/("reordered-"+task+".zip")
        if grades[task]["accepted"]:
            require(old["delivery.zip"] == read(product), "product changed")
        else:
            require(not product.exists(), "unexpected product")
    print("PASS separate follow-up, all three reorders, grades, control and shipments")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--held", type=Path)
    args = parser.parse_args()
    if args.pack:
        pack(args.pack)
    with TemporaryDirectory() as tmp:
        replay(Path(tmp), args.held)
