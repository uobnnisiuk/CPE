"""Offline evaluation. Keep the E8 external inspection contract for every arm."""
from collections import Counter
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "examples/e9/final"
PUBLIC_HASHES = {
    "east": "b4e7eccd2bc6f6ea041fe55e26981d604a25fe9e83c5604625f994adefce7c52",
    "fleet": "e335c577b10dcfed8b050d1bd85a19a89063c280ccd37c8544685111c2ef9443",
    "grove": "cea809824d52d7bfa9c1bcce42f408385f8bb8775b6ee8859ba79dd205ee546e",
    "harbor": "ea5170ed92bfab8c8f2090942d13eb496c6f01c70ee2f5814debf41142978158",
    "ivory": "b37f8c57ff02fe11679e40549d2da33832d2b4769e86d162d27c8c3ec34f41f6",
    "jetty": "84ccb9d6acb75cc1e44a9892f9cfc0d4d8562bcc6f6d474ecba82fd910f10306"
}
PINS = "023e6ff6f63d95a4f795a39da7f00d7e08fccec424dc98bd07e4dfd852702347"
BASE = "23b292519faf5ce997d24c53df329bd7e64e4cbc"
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
        ["git", "rev-parse", "--verify", "refs/tags/cpe-e8-v1^{commit}"], cwd=ROOT)
    grader.require(ref.decode().strip() == BASE)
    blob = subprocess.check_output(["git", "show", BASE + ":" + grader.WORKER], cwd=ROOT)
    grader.require(grader.digest(blob) == WORKER)
    return grader, blob


def main(runs, held, output):
    grader, blob = inspector()
    grader.require(not output.exists() and not output.is_symlink())
    grader.require(all(p.is_dir() and not p.is_symlink() and not output.resolve().is_relative_to(p.resolve())
                       for p in (runs, held, PUBLIC)))
    raw = grader.read(held.parent / "grading.json")
    grader.require(grader.digest(raw) == PINS)
    pins = json.loads(raw)
    grader.require(pins.keys() == PUBLIC_HASHES.keys())
    for task, expected in pins.items():
        public = grader.read(PUBLIC / (task + ".json"))
        private = grader.read(held / (task + ".json"))
        grader.require(grader.digest(public) == PUBLIC_HASHES[task] and grader.digest(private) == expected)
        api = json.loads(public)["interface"]
        grader.require(len(api["tests"]) == 4 and len(json.loads(private)[api["name"]]) == 12)
    with TemporaryDirectory() as tmp:
        worker = Path(tmp) / "worker.py"
        worker.write_bytes(blob)
        scores = {p.name: grader.grade(p, "external", held, pins, worker) for p in sorted(runs.iterdir())}
        counts = Counter(s["task"] for s in scores.values())
        grader.require(counts.keys() == pins.keys() and len(set(counts.values())) == 1)
    with output.open("x") as stream:
        json.dump(scores, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print("graded", len(scores), "inconclusive", sum(v["inconclusive"] for v in scores.values()))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: python3 -I -B grade_e9.py RUNS HELD_DIR OUT")
    try:
        main(*map(Path, sys.argv[1:]))
    except Exception:
        sys.exit("grading failed, check E8 tag, complete inputs and unused output path")
