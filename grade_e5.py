"""Offline E5 acceptance with the grader and isolated worker from cpe-e4-v1."""
from hashlib import sha256
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import time


ROOT = Path(__file__).resolve().parent
E4 = ROOT / "examples/e4"
PUBLIC = {"known": E4 / "main", "final": ROOT / "examples/e5/final"}
E4_PINS = "c38543dc37b694d55cf6fcfcc4227736d39663fd31f3784f19a0b6244cb6cc8a"
PINS = {"known": E4_PINS, "direct": E4_PINS,
        "final": "dae84d51239adec34883885f659b7ec34e758fb49a16186d0e989a0749237aee"}
TAG = "refs/tags/cpe-e4-v1"
COMMIT = "6955cfe720de43bcf1f094cef2137ac7f1c97db2"
WORKER = "cpe/generative/worker.py"
SOURCES = {
    "grade_e4.py": "6c3e1db03d3f47f252e9ddab6ab89e723857b84ac23c6324e29e7226f66bf2c1",
    WORKER: "6325aaa168ce9f5e0f2f66e8ca79befaec9c1c92acddd38d868ecb5c7fe39703",
}


def load_grader(root):
    """Load verified code from a clean archive, independent of the working tree."""
    ref = subprocess.check_output(["git", "rev-parse", "--verify", TAG + "^{commit}"], cwd=ROOT)
    if ref.strip().decode() != COMMIT:
        raise ValueError("unexpected E4 revision")
    raw = subprocess.check_output(["git", "archive", "--format=tar", COMMIT, *SOURCES], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        for name, digest in SOURCES.items():
            blob = archive.extractfile(name).read()
            if sha256(blob).hexdigest() != digest:
                raise ValueError("unexpected E4 source")
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(blob)
    spec = importlib.util.spec_from_file_location("grade_e4", root / "grade_e4.py")
    grader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(grader)
    grader.WORKER = root / WORKER
    return grader


def direct(grader, path, held, pins):
    start = time.monotonic_ns()
    files = grader.sealed(path)
    meta = json.loads(files["case.json"])
    task, suite = meta["task"], meta["suite"]
    grader.require(suite in ("main", "holdout") and task in pins and Path(task).name == task)
    public = grader.read(E4 / suite / (task + ".json"))
    private = grader.read(held / (task + ".json"))
    grader.require(grader.hash_bytes(public) == meta["attachment"] and
                   grader.hash_bytes(private) == pins[task])
    functions = json.loads(public)["functions"]
    target, = [f for f in functions if f["name"] == meta["node"]]
    tests = json.loads(private)
    grader.require(not target["uses"] and tests.keys() == {f["name"] for f in functions})
    hidden = dict(target, tests=tests[target["name"]])
    grader.require(len(hidden["tests"]) >= 5 and all(
        set(t) == {"args", "expected"} and len(t["args"]) == len(target["args"])
        for t in hidden["tests"]))
    record = dict(task=task, private_hash=pins[task],
                  manifest=grader.hash_bytes(grader.read(path / "manifest.json")))
    for prefix, blob in [("first_", files["initial.py"]), ("", files.get("revised.py"))]:
        for key, function in [("public", target), ("private", hidden)]:
            verdict, checked = grader.check(blob, [function]) if blob is not None else ("NotRun", 0)
            record[prefix + key] = verdict
            record[prefix + key + "_checked"] = checked
        record["first" if prefix else "accepted"] = all(
            record[prefix + k] == "Pass" for k in ("public", "private"))
    record["inconclusive"] = "Inconclusive" in record.values()
    record["elapsed_ns"] = time.monotonic_ns() - start
    return record


def main(suite, runs, held, output):
    public = [E4 / "main", E4 / "holdout"] if suite == "direct" else [PUBLIC[suite]]
    with TemporaryDirectory() as tmp:
        grader = load_grader(Path(tmp))
        grader.require(not output.exists() and not output.is_symlink())
        grader.require(all(p.is_dir() and not p.is_symlink() and
                           not output.resolve().is_relative_to(p.resolve())
                           for p in [runs, held, *public]))
        raw = grader.read(held.parent / "grading.json")
        grader.require(grader.hash_bytes(raw) == PINS[suite])
        pins = json.loads(raw)
        scores = {}
        for path in sorted(runs.iterdir()):
            if suite == "direct":
                scores[path.name] = direct(grader, path, held, pins)
            else:
                scores[path.name] = grader.grade(path, PUBLIC[suite], held, pins)
        grader.require(scores)
    with output.open("x") as stream:
        json.dump(scores, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print("graded", len(scores), "inconclusive", sum(v["inconclusive"] for v in scores.values()))


if __name__ == "__main__":
    if len(sys.argv) != 5 or sys.argv[1] not in PINS:
        sys.exit("usage: python3 -B grade_e5.py {known,final,direct} PUBLIC_RUNS_DIR PRIVATE_HELD_DIR OUT_JSON")
    try:
        main(sys.argv[1], *map(Path, sys.argv[2:]))
    except Exception:
        sys.exit("grading failed, check E4 tag, input integrity and unused output path")
