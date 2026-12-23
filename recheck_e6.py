"""Recompute public metrics, replay through release gates, optionally rescore offline."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from audit_e6 import archive, Transcript, check, ROOT, CANDIDATE
from cpe.generative import runtime
from cpe.generative.llama import PROFILE
from cpe.plant import Plant, read, decode
from grade_e6 import PUBLIC
from results_e6 import ARMS, ORDERS, results


def materialize(root, suite):
    for name, data in archive(suite).items():
        path = root/suite/name
        check(path.resolve().is_relative_to((root/suite).resolve()), "archive path")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(data)


def recheck_release(store, suite, route, path):
    """Bind production decisions again against the installed code. No new performance claim."""
    for task, seed in ORDERS[suite]:
        name = f"{route}-{task}-{seed}"
        old = path/"runs"/name
        events = [decode(line) for line in read(old/"events.jsonl").splitlines()]
        model = Transcript(PROFILE, [e["details"] for e in events if e["event"] == "Inference"])
        source = PUBLIC[suite]/(task+".json")
        new = runtime.submit(store, name, decode(read(source))["request"], source, model, seed, route=route)
        prior = decode(read(old/"summary.json"))
        for field in ("test_ns", "inference_ns"):
            prior.pop(field)
            new.pop(field)
        check(new == prior and next(model.calls, None) is None, "release outcome " + name)
        for filename in ("first.py", "delivery.zip"):
            a, b = old/filename, store.lookup(name)/filename
            check(a.exists() == b.exists() and (not a.exists() or read(a) == read(b)), "artifact " + name)
    print(suite, route, len(ORDERS[suite]), "release decisions matched")


def rescore(suite, folder, held):
    target = folder/"regrade.json"
    subprocess.run([sys.executable, "-I", "-B", ROOT/"grade_e6.py", suite,
                    folder/"runs", held, target], check=True)
    def without_time(file):
        scores = decode(read(file))
        for score in scores.values():
            score.pop("elapsed_ns")
        return scores
    check(without_time(target) == without_time(folder/"grade.json"), "independent rescore")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--held", nargs=2, type=Path, metavar=("E4", "E6"))
    args = parser.parse_args()
    worker = "cpe/generative/worker.py"
    check(read(ROOT/worker) == subprocess.check_output(
        ["git", "show", CANDIDATE + ":" + worker], cwd=ROOT), "acceptance version")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        store = Plant(root/"recheck")
        for suite, arms in ARMS.items():
            materialize(root, suite)
            for arm in arms:
                folder = root/suite/arm
                recheck_release(store, suite, arm, folder)
                if args.held:
                    rescore(suite, folder, args.held[0 if suite == "known" else 1])
        check(results(root) == decode(read(ROOT/"records/e6/results.json")), "metrics drift")
    print("PASS release replay and metrics" + (" with independent rescore" if args.held else ""))


if __name__ == "__main__":
    main()
