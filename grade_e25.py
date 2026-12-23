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
PUBLIC = ROOT / "examples/e25"
PUBLIC_HASHES = {
    "kiln": "b18a8d869134ed5ec8579a9d73a1e880b18ac08b698b23d7a630054c7e182176",
    "credits": "5d528572be6a66cd95cf2e16275e75d5e05d69aaf7d4514c95f845ce5335b758",
    "contour": "56d963e288819a97bffbd5c782d7de56182a6bf2821dcf535b7ccf02629d0c19",
    "batches": "857031cc46527f9dc6f912ec328c0d3adab8b834fd07ba7c288265fb561bccc0",
    "runoff": "8764ad6faafa2f9e73778579d30a499225ddba009d929b0a7b61df75507bcdaa"
}
CHECK_HASHES = {
    "kiln": "d24ff66f517fab051b0436f075b5f4a7d8bea6f8df57d16beebcb9b809b9010e",
    "credits": "d99559c8a220506989c0cb51a6b080981c2ab5cf3dfe2f74a2ed4930a11aaab8",
    "contour": "899b7385f894d57740c65b398d5c40a0867ea243f2ce7dfb423d23128d1e391a",
    "batches": "157e87adacf93b8d3fd68b2b3464cb19e6aeca68dc8a62f2b9a19f87c63fdee9",
    "runoff": "6f904d0eb8343c0f63992f43a83c96ff5a1880687c0a0f3d464b9c35834c1730"
}
PINS = "45d7221be3aab12d1636fb48d886ae1eb3f4819bacb7bc201a8f5d871cd53ef2"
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
    grader.require(pins.keys() == PUBLIC_HASHES.keys() == CHECK_HASHES.keys())
    for task, expected in pins.items():
        public = grader.read(PUBLIC / (task + ".json"))
        private = grader.read(held / (task + ".json"))
        grader.require(grader.digest(public) == PUBLIC_HASHES[task] and grader.digest(private) == expected)
        api = json.loads(public)["interface"]
        checks = grader.read(PUBLIC / "checks" / (task + ".json"))
        grader.require(grader.digest(checks) == CHECK_HASHES[task])
        groups = (api["tests"], json.loads(checks), json.loads(private)[api["name"]])
        grader.require(tuple(map(len, groups)) == (5, 12, 24))
        inputs = set()
        for rows in groups:
            for row in rows:
                values, = row["args"]
                grader.require(type(values) is list and len(values) <= 32 and all(
                    type(n) is int and -1000 <= n <= 1000 for n in values))
                grader.require(row["expected"].keys() == api["fields"].keys()
                               and all(type(n) is int for n in row["expected"].values()))
                inputs.add(tuple(values))
        grader.require(len(inputs) == 41)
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
        sys.exit("usage: python3 -I -B grade_e25.py RUNS HELD_DIR OUT")
    try:
        main(*map(Path, sys.argv[1:]))
    except Exception:
        sys.exit("grading failed, check E9 tag, complete inputs and unused output path")
