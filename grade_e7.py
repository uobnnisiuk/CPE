"""Grade sealed runs from one E7 arm with the E6 score format and frozen worker."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "examples/e7/external"
PINS = "ac99dedbaed7a1400d7de1a4e0fab1b27cddb543e8fc032b59dbc94f60941a2a"
BASE = "e2332cf5a86ba25c690773b8759794ce37ced69e"
WORKER = "0812ba14224c5f26c29cdf346552e6570c1be7dcfdce19dd25f59a0c8adad5a1"


def main(runs, held, output):
    # Load the sibling grader in isolation without changing the module search path.
    spec = importlib.util.spec_from_file_location("grade_e6", ROOT / "grade_e6.py")
    grader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(grader)
    grader.PUBLIC["external"] = PUBLIC
    grader.require(not output.exists() and not output.is_symlink())
    grader.require(all(p.is_dir() and not p.is_symlink() and not output.resolve().is_relative_to(p.resolve())
                       for p in (runs, held, PUBLIC)))
    raw = grader.read(held.parent / "grading.json")
    grader.require(grader.digest(raw) == PINS)
    pins = json.loads(raw)
    for task, expected in pins.items():
        grader.require(grader.digest(grader.read(held / (task + ".json"))) == expected)
    blob = subprocess.check_output(["git", "show", BASE + ":" + grader.WORKER], cwd=ROOT)
    grader.require(grader.digest(blob) == WORKER)
    with TemporaryDirectory() as tmp:
        worker = Path(tmp) / "worker.py"
        worker.write_bytes(blob)
        scores = {p.name: grader.grade(p, "external", held, pins, worker) for p in sorted(runs.iterdir())}
        grader.require(scores)
    with output.open("x") as stream:
        json.dump(scores, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print("graded", len(scores), "inconclusive", sum(v["inconclusive"] for v in scores.values()))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: python3 -I -B grade_e7.py RUNS HELD_DIR OUT")
    try:
        main(*map(Path, sys.argv[1:]))
    except Exception:
        sys.exit("grading failed, check E6 commit, input integrity and unused output path")
