"""Rebuild E7 metrics, replay the installed version, optionally regrade offline."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from audit_e5 import accept, exposure
from audit_e6 import Transcript, untimed, public_grade
import recheck_e6
from audit_e7 import RECORDS, behavior
from cpe.generative import runtime
from cpe.generative.llama import PROFILE
from cpe.generative.verify import verify
from cpe.plant import Plant, decode, digest, read, require, version
from compare_e7 import CONFIG
import grade_e6
import grade_e7
import release_e7
from results_e7 import results


def unpack(archive, folder):
    with ZipFile(archive) as z:
        for entry in z.infolist():
            path = folder/entry.filename
            require(path.resolve().is_relative_to(folder.resolve()), "unsafe archive")
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(z.read(entry))


def grade_release(runs, held, out):
    """E6 public and private order, inspected with the E6 worker."""
    pins = read(held.parent/"grading.json")
    require(digest(pins) == grade_e6.E6_PINS, "held manifest")
    with TemporaryDirectory() as tmp:
        worker = Path(tmp)/"worker.py"
        raw = subprocess.check_output(["git", "show", grade_e7.BASE+":"+grade_e6.WORKER])
        require(digest(raw) == grade_e7.WORKER, "E6 inspector")
        worker.write_bytes(raw)
        scores = {p.name: grade_e6.grade(p, "external", held, decode(pins), worker)
                  for p in sorted(runs.iterdir())}
        require(scores.keys() == {"release-"+k for k in release_e7.MODES}, "regression inventory")
        with out.open("x") as f:
            json.dump(scores, f, sort_keys=True, indent=2)
            f.write("\n")


def rescore(folder, held, grade):
    grade(folder/"runs", held, folder/"new.json")
    def normalized(file):
        data = decode(read(file))
        for v in data.values():
            v.pop("elapsed_ns")
        return data
    require(normalized(folder/"new.json") == normalized(folder/"grade.json"), "grade mismatch")


def replay(plant, folder, release=False):
    grades = decode(read(folder/"grade.json"))
    if release:
        held_versions = {}
        raw = subprocess.check_output(["git", "show", grade_e7.BASE+":"+grade_e6.WORKER])
        require(digest(raw) == grade_e7.WORKER, "E6 inspector")
        with (folder/"worker.py").open("xb") as f:
            f.write(raw)
        record = decode(read(folder/"release.json"))
        require(record["source"] == "26b469bcff061ac59e6991b3a6ebaba30f363010", "release source")
        outcomes = record["outcomes"]
        require(grades.keys() == outcomes.keys() == {"release-"+k for k in release_e7.MODES},
                "wrong release set")
    for name, score in grades.items():
        old = folder/"runs"/name
        manifest = decode(read(old/"manifest.json"))
        require(digest(read(old/"manifest.json")) == score["manifest"]
                and manifest == {p.name: digest(read(p)) for p in old.iterdir()
                                 if p.name != "manifest.json"}, "ledger")
        arm = name.split("-")[1] if release else folder.name
        route, choice = CONFIG[arm]
        if release:
            route = "partition"
        attachment = release_e7.SOURCE if release else grade_e7.PUBLIC/(score["task"]+".json")
        request = decode(read(attachment))["request"]
        events = map(decode, read(old/"events.jsonl").splitlines())
        model = Transcript(PROFILE, [e["details"] for e in events if e["event"] == "Inference"])
        stats = runtime.submit(plant, name, request, attachment, model, 71,
                               route=route, selection=choice)
        require(next(model.calls, None) is None, "unused generation")
        prior = decode(read(old/"summary.json"))
        fresh = plant.lookup(name)
        def files(directory):
            return {p.name: p.read_bytes() for p in directory.iterdir()}
        require(behavior(files(old), legacy=False) == behavior(files(fresh), legacy=False),
                "plugin decisions or work trace changed")
        if release:
            require(score["task"] == "quartz" and score["status"] == prior["status"]
                    and outcomes[name]["elapsed_ns"] >= prior["test_ns"] + prior["inference_ns"],
                    "release order or cost")
            accept(files(old), score, direct=False)
            exposure(list(map(decode, read(old/"events.jsonl").splitlines())), prior, {}, 71)
            public_grade(folder/"worker.py", True, attachment, files(old), score, held_versions)
            require(all(score[k+"_checked"] == 10 for k in ("first_private", "private")
                        if score[k] == "Pass"), "held coverage")
            require(prior == outcomes[name]["summary"], "release metrics")
            proof = verify(old, attachment, request) if score["delivered"] else None
            require(proof == outcomes[name]["verified"], "release verification")
            if score["accepted"]:
                require(proof and read(old/"delivery.zip") == read(RECORDS/"quartz.zip"),
                        "release product copy")
            require(untimed(files(old)) == untimed(files(fresh)), "release drift")
        for key in ("test_ns", "inference_ns"):
            prior.pop(key)
            stats.pop(key)
        require(stats == prior, "trial decision drift")
        for f in ("first.py", "delivery.zip"):
            a, b = old/f, fresh/f
            require(a.exists() == b.exists() and (not a.exists() or read(a) == read(b)), "product drift")
    print("rechecked", len(grades), "orders", folder.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--held", nargs=2, type=Path, metavar=("E6", "E7"))
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        store = Plant(root/"replay")
        runs = root/"comparison"
        unpack(RECORDS/"comparison.zip", runs)
        require(version(results(runs)) == version(decode(read(RECORDS/"results.json"))), "aggregate drift")
        for arm in CONFIG:
            replay(store, runs/arm)
            if args.held:
                rescore(runs/arm, args.held[1], grade_e7.main)
        folder = root/"release"
        unpack(RECORDS/"release.zip", folder)
        replay(store, folder, True)
        if args.held:
            rescore(folder, args.held[0], grade_release)
        # Replay E6 transcripts under E7 defaults with their original route and seed.
        prior_store = Plant(root/"prior")
        for suite, arms in recheck_e6.ARMS.items():
            recheck_e6.materialize(root, suite)
            for arm in arms:
                recheck_e6.recheck_release(prior_store, suite, arm, root/suite/arm)
        print("PASS installed behavior and public metrics", "and independent rescore" if args.held else "")


if __name__ == "__main__":
    main()
