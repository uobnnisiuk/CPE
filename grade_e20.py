"""Offline evaluation. Keep the E9 external inspection contract for every arm."""
from collections import Counter
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "examples/e20"
PUBLIC_HASHES = {
    "parcel": "de3dc17f9e872bda3eaf704cc9fc3edbb5d958e382071eb287f7240065fd2307",
    "gauge": "f92155abc32bed213f011f5c8c37534b84e9415a89d29d19b2aba89b5da3a994",
    "ledger": "ecacb5a481d17479ba494506f7094013092c01ba082ff9623e5e0775d7b7d366",
    "bulletin": "49dbeb8ba28ddf601cf3f9b36a26631a5f7e126b606af02d7c807ba50a69d387"
}
PINS = "6301c1db8ef33d6e816d030eceeac84706aa16f785cb2011ec84537a1aadff58"
BASE = "5fddf77556a74f3036e7151232d46fb768ec0440"
WORKER = "1a2a20ab666782096ce99dae42df5c855bb4320cfd88efa1b0a56e81b22080fb"
GRADER = "779704b38d2d51fe04dbdfa70fe45c46ac6de7cb6c329e00ded55a6ecce0970a"


def inspector():
    # Read only trusted, pinned files. Do not add the production tree to sys.path.
    path = ROOT / "grade_e6.py"
    if path.is_symlink() or sha256(path.read_bytes()).hexdigest() != GRADER:
        raise ValueError("grader version")
    spec = importlib.util.spec_from_file_location("grade_e6", path)
    grader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(grader)
    grader.PUBLIC["external"] = PUBLIC
    ref = subprocess.check_output(
        ["git", "rev-parse", "--verify", "refs/tags/cpe-e9-v1^{commit}"], cwd=ROOT)
    grader.require(ref.decode().strip() == BASE)
    blob = subprocess.check_output(["git", "show", BASE + ":" + grader.WORKER], cwd=ROOT)
    grader.require(grader.digest(blob) == WORKER)
    return grader, blob


def checked_cases(grader, held):
    raw = grader.read(held.parent / "grading.json")
    grader.require(grader.digest(raw) == PINS)
    pins = json.loads(raw)
    grader.require(pins.keys() == PUBLIC_HASHES.keys())
    for task, expected in pins.items():
        public = grader.read(PUBLIC / (task + ".json"))
        private = grader.read(held / (task + ".json"))
        grader.require(grader.digest(public) == PUBLIC_HASHES[task] and grader.digest(private) == expected)
        api = json.loads(public)["interface"]
        grader.require(len(api["tests"]) == 5 and len(json.loads(private)[api["name"]]) == 24)
    return pins


def main(runs, held, output):
    grader, blob = inspector()
    grader.require(not output.exists() and not output.is_symlink())
    grader.require(all(p.is_dir() and not p.is_symlink() and not output.resolve().is_relative_to(p.resolve())
                       for p in (runs, held, PUBLIC)))
    pins = checked_cases(grader, held)
    with TemporaryDirectory() as tmp:
        worker = Path(tmp) / "worker.py"
        worker.write_bytes(blob)
        scores = {p.name: grader.grade(p, "external", held, pins, worker) for p in sorted(runs.iterdir())}
        counts = Counter(s["task"] for s in scores.values())
        grader.require(counts.keys() == pins.keys() and len(set(counts.values())) == 1)
    grader.require(pins == checked_cases(grader, held))
    grader.require({p.name for p in runs.iterdir()} == scores.keys())
    for name, score in scores.items():
        grader.require(grader.sealed(runs / name)[1] == score["manifest"])
    with output.open("x") as stream:
        json.dump(scores, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print("graded", len(scores), "inconclusive", sum(v["inconclusive"] for v in scores.values()))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: python3 -I -B grade_e20.py RUNS HELD_DIR OUT")
    try:
        main(*map(Path, sys.argv[1:]))
    except Exception:
        sys.exit("grading failed, check E9 tag, complete inputs and unused output path")
