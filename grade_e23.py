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
INITIAL = ROOT / "examples/e23"
INITIAL_HASHES = {
    "radio": "020bc1b6329484b9cefc6399d717da719d25da682e91391c6e9f60b2d3873729",
    "invoice": "f39ffe45592e47ece949cb4f251532791d72a10fa63a818718f17a0acb41ce9a",
    "route": "5a0737da8d4dacab4d03271db70e5f0b29ac72211d8cfd0f8da953ff0428997d",
    "printshop": "e48dc2d5583e838c45b389524ba5b1179853991ac444cc59bcbfd3fae52f3103"
}
POOL_HASHES = {
    "radio": "b6fc0e2af3ed905a1369ef04f68ee67f8333ce5edfaf93ab41977f628a545906",
    "invoice": "7bbd4538f90e2e8be7dcd483d8093233a89786510b86728b14626c9c512c3f07",
    "route": "60bbeeb08266062be24fae8c41cee92bee8916dd753b2668299290aae0d4371b",
    "printshop": "9226055984d73552797273c007c463f079df01857d3d0c5f300158ab04d4db50"
}
OWNER_HASHES = {
    "radio": "19cf92f5dbca4dee8fd151511987370d25519ea8d1d87e1294c546f64ab205c9",
    "invoice": "21697f6603f0e1beb6f9524a46200eab681f837f67a0cbc8c8b79370e884ddbe",
    "route": "b77010214880cbd255a4b24b828fb514d6cfc66ca9dc553528059a1590be636d",
    "printshop": "5e4660e9d329bcef096bea12b83f819577ec65496765f0f3ed07b0afa7f1b433"
}
PUBLIC, PUBLIC_HASHES = INITIAL, INITIAL_HASHES.copy()
PINS = "eefe2810332aa3f0d86b6b7705a2ae04a45d4233347c48903d0aa6fe89a16334"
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
        sys.exit("usage: python3 -I -B grade_e23.py FINAL_DIR RUNS HELD_DIR OUT")
    try:
        configure(sys.argv[1])
        main(*map(Path, sys.argv[2:]))
    except Exception:
        sys.exit("grading failed, check E9 tag, complete inputs and unused output path")
