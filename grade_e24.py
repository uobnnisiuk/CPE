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
PUBLIC = ROOT / "examples/e24"
PUBLIC_HASHES = {
    "survey": "538987f1c7d2eac426ac9868ddef48c1ffdc37115e4e717a502c4ea987cf37a4",
    "reservoir": "d93c6a88480ade8fb1290bd774f56029f1ea0996311e1971fc0b13e1f877b0f1",
    "tuning": "5175db7f64b7cd1f710121d2bf9f645e0fdbadcbdbf37726c6e9a2b6975a1374",
    "cable": "bf7f647e5c2ec130f5b7ff4f145677fc6d735cd732875897136f12b590865613"
}
CHECK_HASHES = {
    "survey": "3418732580c0bbeb776c1df808c0d31d439a8cb5a68c01bc7404f6d5e3dbfe00",
    "reservoir": "be8d6d2e31bd7585bf432d10bb064733864fd954f9d800547637a300f8d9f3b1",
    "tuning": "6cdb8256b459bd6a0777de2f63c45682a0837c44ad17c17484948554aa47bf80",
    "cable": "a10a14d025b3f8ac84a5032337d92220876e600bc973edd741667b79e770aa76"
}
PINS = "1b97e4d652acb3438ac47f417d1741522f128a8b434210ece3f235bfb6a64b2e"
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
        tests = grader.read(PUBLIC / "checks" / (task + ".json"))
        grader.require(grader.digest(tests) == CHECK_HASHES[task])
        groups = (api["tests"], json.loads(tests), json.loads(private)[api["name"]])
        grader.require(list(map(len, groups)) == [5, 12, 24])
        seen = set()
        for cases in groups:
            for row in cases:
                args, result = row["args"], row["expected"]
                grader.require(set(row) == {"args", "expected"} and len(args) == 1
                               and type(args[0]) is list and len(args[0]) <= 32
                               and all(type(v) is int and -1000 <= v <= 1000 for v in args[0])
                               and result.keys() == api["fields"].keys()
                               and all(type(v) is int for v in result.values()))
                grader.require(tuple(args[0]) not in seen)
                seen.add(tuple(args[0]))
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
        sys.exit("usage: python3 -I -B grade_e24.py RUNS HELD_DIR OUT")
    try:
        main(*map(Path, sys.argv[1:]))
    except Exception:
        sys.exit("grading failed, check E9 tag, complete inputs and unused output path")
