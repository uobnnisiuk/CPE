"""Independent E9 rescoring for the exact two-order pilot."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import grade_e9

TASKS = {"fleet", "harbor"}


def main(runs, held, output):
    grader, blob = grade_e9.inspector()
    pins_file = held.parent/"grading.json"
    raw = grader.read(pins_file)
    grader.require(grader.digest(raw) == grade_e9.PINS)
    pins = json.loads(raw)
    grader.require(not output.is_symlink() and all(
        p.is_dir() and not p.is_symlink() and not output.resolve().is_relative_to(p.resolve())
        for p in (runs, held, grade_e9.PUBLIC)))
    grader.require(set(runs.iterdir()) == {runs/k for k in TASKS})
    scores = {}
    with TemporaryDirectory() as work:
        worker = Path(work)/"worker.py"
        worker.write_bytes(blob)
        for name in sorted(TASKS):
            source = grade_e9.PUBLIC/(name+".json")
            grader.require(grader.digest(grader.read(source)) == grade_e9.PUBLIC_HASHES[name])
            result = grader.grade(runs/name, "external", held, pins, worker)
            grader.require(result["task"] == name and
                           result["manifest"] == grader.sealed(runs/name)[1])
            scores[name] = result
    grader.require(grader.read(pins_file) == raw)
    with output.open("x") as stream:
        json.dump(scores, stream, sort_keys=True, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
