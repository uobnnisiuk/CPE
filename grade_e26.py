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
PUBLIC = ROOT / "examples/e26"
PUBLIC_HASHES = {
    "backlog": "8a4585e0feb009e4a8357f6db01acbed67388e9095405739343aa53a24d9c19e",
    "ballots": "3fe6d57fb543de1375eb029e341b2cf748b5989c385d7fb6fa74fc0a99387829",
    "clearing": "db7133aa67caf2d24cab5897abecbba39b20f232539ccb2013f58d2e13cb8c21",
    "descent": "242f247b8012e8b5854fbba92b3458e0123c86c934a440c8396d19641b26860b",
    "frost": "9029d4d3e44e46ce9fd3fae9ecd026bbfa51dc5b9228cd2b8a0fca46595d6c14"
}
CHECK_HASHES = {
    "backlog": "0e4f10d753bdef609744dba997cfd45f52bceb01d97777264c3f7f97e078c4b0",
    "ballots": "c5a2d3426cb8619296e5f21ed04b321f3cfd1c9b4c87bc633d6de65064f2a138",
    "clearing": "7975c171d8d34329752d36b31ef33d33170a4af9b921d7e9d0e49f2ff25b5b4b",
    "descent": "d15321dbf227230c868d94fbf9d587740ffe7e419455a373e42c3c42b32453d0",
    "frost": "97f2c5701030fdf46977d53c52249a48192249d5da290eb4628fd19e40a2754d"
}
PINS = "eb5f30ade5825cadc6bf86aab5f1862cdf62760f8b7c5e6b466781e7274e1a8d"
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
        qa = grader.read(PUBLIC / "checks" / (task + ".json"))
        grader.require(grader.digest(qa) == CHECK_HASHES[task])
        sets = api["tests"], json.loads(qa), json.loads(private)[api["name"]]
        grader.require(list(map(len, sets)) == [5, 12, 24])
        grader.require(len({tuple(case["args"][0]) for suite in sets for case in suite}) == 41)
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
        sys.exit("usage: python3 -I -B grade_e26.py RUNS HELD_DIR OUT")
    try:
        main(*map(Path, sys.argv[1:]))
    except Exception:
        sys.exit("grading failed, check E9 tag, complete inputs and unused output path")
