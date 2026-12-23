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
INITIAL = ROOT / "examples/e22"
INITIAL_HASHES = {
    "offset": "67e03dd185e6f24c28e2150e6693646f4635fbfb72d36a0877df6d8b23d74963",
    "studio": "8824687a3613d9bc817d240f571352fad815c45583153ba28d0047d15ed1db22",
    "triage": "958c54887dfe06963a50d92404ebff3a3badce27481639dbf10ffbed22f6623a",
    "cycle": "6cf02e0133191638ddbf80b60e056a376a309bb8a2a8334105a27c8d4c95ec6b"
}
POOL_HASHES = {
    "offset": "3bf868a32f33253b7ddbc45dd98ed612dbb404f994d261bee091dd315b8a9a29",
    "studio": "9d6486ca1ee1930a5969f7a31b5cf9cfbab71de465160bcc166aa26a7559169f",
    "triage": "e320b2286ba4fd03024fc7645974e1cd92c1ea2d9afbe773c0a304363b185898",
    "cycle": "497561fa2a0fce7164e8d493fa440771199db1aa69e2e10e32fcaa39df8d8b58"
}
OWNER_HASHES = {
    "offset": "9975de2c43d2d0431e1a6af0ccbfa96b7fa24439fa96eb08f7744908a8889cc5",
    "studio": "3fec54b08ba74e8a4697b41adbb7ae293d6a57f12a04c97df9125e09d6b012e9",
    "triage": "6c50b6c1252eaba8d94aae4c1db34c515b85c479aaf253510f5e693a3fab4fec",
    "cycle": "503425c49f882aa2040599af3c8f0d96a07dce17a1166536de735646a7f672fd"
}
PUBLIC, PUBLIC_HASHES = INITIAL, INITIAL_HASHES.copy()
PINS = "f74b1fe59d25d3a87e54d1735ba12a267ed8a88e72c5004c4fbc92e6de5b6342"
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


def _parse(raw):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("duplicate key")
        return result
    return json.loads(raw, object_pairs_hook=unique)


def _key(value):
    # Do not accept bool or float in place of int, even when values compare equal.
    return json.dumps(value, sort_keys=True, allow_nan=False)


def _contract(grader, folder, task):
    path = task + ".json"
    initial = grader.read(INITIAL / path)
    pool = grader.read(INITIAL / (task + "-pool.json"))
    grader.require(grader.digest(initial) == INITIAL_HASHES[task] and
                   grader.digest(pool) == POOL_HASHES[task])
    order, pool = _parse(initial), _parse(pool)
    raw = grader.read(folder / path)
    final = _parse(raw)
    cases = final["interface"]["tests"]
    grader.require(type(cases) is list and len(cases) == 5 and len(pool) == 32)
    extra = cases.pop()
    grader.require(_key(order) == _key(final) and set(extra) == {"args", "expected"})
    grader.require(set(extra["expected"]) == set(order["interface"]["fields"]) and
                   all(type(x) is int for x in extra["expected"].values()))
    index = list(map(_key, pool)).index(_key(extra["args"]))
    return grader.digest(raw), order["interface"]["name"], index, extra


def configure(folder):
    """Bind one finalized group. Private owner answers are checked at grading."""
    global PUBLIC, PUBLIC_HASHES
    folder = Path(folder)
    grader, _ = inspector()
    grader.require(folder.is_dir() and not folder.is_symlink())
    hashes = {task: _contract(grader, folder, task)[0] for task in INITIAL_HASHES}
    PUBLIC, PUBLIC_HASHES = folder, hashes


def checked_cases(grader, held):
    raw = grader.read(held.parent / "grading.json")
    grader.require(grader.digest(raw) == PINS)
    pins = _parse(raw)
    grader.require(pins.keys() == PUBLIC_HASHES.keys() == INITIAL_HASHES.keys())
    owner = held.parent / "owner"
    grader.require(owner.is_dir() and not owner.is_symlink())
    for task, expected in pins.items():
        digest, name, index, extra = _contract(grader, PUBLIC, task)
        answers = grader.read(owner / (task + ".json"))
        private = grader.read(held / (task + ".json"))
        grader.require(digest == PUBLIC_HASHES[task] and grader.digest(private) == expected and
                       grader.digest(answers) == OWNER_HASHES[task])
        rows = _parse(answers)
        grader.require(len(rows) == 32 and _key(rows[index]) == _key(extra))
        grader.require(len(_parse(private)[name]) == 24)
    return pins


def main(runs, held, output):
    grader, blob = inspector()
    grader.require(not output.exists() and not output.is_symlink())
    grader.require(all(p.is_dir() and not p.is_symlink() and not output.resolve().is_relative_to(p.resolve())
                       for p in (runs, held, held.parent / "owner", PUBLIC, INITIAL)))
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
    if len(sys.argv) != 5:
        sys.exit("usage: python3 -I -B grade_e22.py FINAL_DIR RUNS HELD_DIR OUT")
    try:
        configure(sys.argv[1])
        main(*map(Path, sys.argv[2:]))
    except Exception:
        sys.exit("grading failed, check E9 tag, complete inputs and unused output path")
