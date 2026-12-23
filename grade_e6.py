"""Grade sealed Plant runs offline. Only a candidate and its tests reach the worker."""
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from zipfile import ZipFile, ZIP_STORED


ROOT = Path(__file__).resolve().parent
PUBLIC = {"known": ROOT / "examples/e4/main",
          "specified": ROOT / "examples/e6/specified",
          "external": ROOT / "examples/e6/external"}
E4_PINS = "c38543dc37b694d55cf6fcfcc4227736d39663fd31f3784f19a0b6244cb6cc8a"
E6_PINS = "dc1d0c2bd71f0cf1688e0b021041dff47628970cf62efab8a80232c9da028374"
WORKER = "cpe/generative/worker.py"
E5_COMMIT = "b8c09f8b150ae766eae4470b54a19b80334b0940"
E5_WORKER = "d4e243cbd33f8c32161e29399328f3890ed8087184d35305eaa5ba0fc95a4189"


def require(ok):
    if not ok:
        raise ValueError("invalid evidence")


def read(path):
    require(path.is_file() and not path.is_symlink())
    return path.read_bytes()


def digest(data):
    return sha256(data).hexdigest()


def worker_path(tmp, external):
    if external:
        return ROOT / WORKER
    ref = subprocess.check_output(
        ["git", "rev-parse", "--verify", "refs/tags/cpe-e5-v1^{commit}"], cwd=ROOT)
    require(ref.strip().decode() == E5_COMMIT)
    blob = subprocess.check_output(["git", "show", E5_COMMIT + ":" + WORKER], cwd=ROOT)
    require(digest(blob) == E5_WORKER)
    path = tmp / "worker.py"
    path.write_bytes(blob)
    return path


def sealed(path):
    """Check every digest, retaining only the summary and candidate artifacts."""
    require(path.is_dir() and not path.is_symlink())
    raw = read(path / "manifest.json")
    manifest = json.loads(raw)
    require({p.name for p in path.iterdir()} == manifest.keys() | {"manifest.json"}
            and "manifest.json" not in manifest)
    files = {}
    for name, expected in manifest.items():
        blob = read(path / name)
        require(digest(blob) == expected)
        if name in ("summary.json", "first.py", "delivery.zip"):
            files[name] = blob
    return files, digest(raw)


def solution(blob):
    with ZipFile(io.BytesIO(blob)) as archive:
        item, = archive.infolist()
        require(item.orig_filename == "solution.py" and 0 < item.file_size <= 24000
                and item.compress_type == ZIP_STORED)
        return archive.read(item)


def check(worker, external, blob, functions):
    if blob is None:
        return "NotRun", 0
    expected = sum(len(f["tests"]) for f in functions)
    payload = dict(source=blob.decode(), functions=functions)
    if external:
        payload["external"] = True
    try:
        proc = subprocess.run([sys.executable, "-I", "-B", worker],
                              input=json.dumps(payload, allow_nan=False).encode(),
                              capture_output=True, timeout=6, env={}, cwd="/", check=True)
        answer = json.loads(proc.stdout)
        n, verdict = answer["checked"], answer["verdict"]
        if type(n) is int and 0 <= n <= expected and type(answer["errors"]) is list:
            if verdict == "Pass" and n == expected and not answer["errors"]:
                return verdict, n
            if verdict in ("Fail", "Inconclusive"):
                return verdict, n
    except (OSError, ValueError, subprocess.SubprocessError, TypeError, LookupError):
        pass
    return "Inconclusive", 0


def grade(path, suite, held, pins, worker):
    start = time.monotonic_ns()
    files, manifest = sealed(path)
    meta = json.loads(files["summary.json"])
    task, status = meta["task"], meta["status"]
    require(task in pins and Path(task).name == task and status in ("Delivered", "Blocked", "Exhausted"))
    require(("delivery.zip" in files) == (status == "Delivered"))
    raw = read(PUBLIC[suite] / (task + ".json"))
    private = read(held / (task + ".json"))
    require(digest(raw) == meta["attachment"] and digest(private) == pins[task])
    order = json.loads(raw)
    external = suite == "external"
    if external:
        api = order["interface"]
        functions = [dict(name=api["name"], args=api["args"], spec=api["spec"],
                          uses=[], tests=api["tests"])]
    else:
        functions = order["functions"]
    tests = json.loads(private)
    require(tests.keys() == {f["name"] for f in functions})
    hidden = [dict(f, tests=tests[f["name"]]) for f in functions]
    for f in hidden:
        require(len(f["tests"]) >= 5 and all(set(t) == {"args", "expected"}
                and len(t["args"]) == len(f["args"]) for t in f["tests"]))
    record = dict(task=task, status=status, delivered=status == "Delivered",
                  private_hash=pins[task], manifest=manifest)
    final = solution(files["delivery.zip"]) if record["delivered"] else None
    for prefix, blob in [("first_", files.get("first.py")), ("", final)]:
        for key, cases in (("public", functions), ("private", hidden)):
            verdict, checked = check(worker, external, blob, cases)
            record[prefix + key] = verdict
            record[prefix + key + "_checked"] = checked
        record["first" if prefix else "accepted"] = all(
            record[prefix + k] == "Pass" for k in ("public", "private"))
    record["false_accept"] = record["delivered"] and "Fail" in (record["public"], record["private"])
    record["inconclusive"] = "Inconclusive" in record.values()
    record["elapsed_ns"] = time.monotonic_ns() - start
    return record


def main(suite, runs, held, output):
    require(not output.exists() and not output.is_symlink())
    require(all(p.is_dir() and not p.is_symlink() and not output.resolve().is_relative_to(p.resolve())
                for p in (runs, held, PUBLIC[suite])))
    raw = read(held.parent / "grading.json")
    require(digest(raw) == (E4_PINS if suite == "known" else E6_PINS))
    pins = json.loads(raw)
    with TemporaryDirectory() as tmp:
        worker = worker_path(Path(tmp), suite == "external")
        scores = {p.name: grade(p, suite, held, pins, worker) for p in sorted(runs.iterdir())}
        require(scores)
    with output.open("x") as stream:
        json.dump(scores, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print("graded", len(scores), "inconclusive", sum(v["inconclusive"] for v in scores.values()))


if __name__ == "__main__":
    if len(sys.argv) != 5 or sys.argv[1] not in PUBLIC:
        sys.exit("usage: python3 -I -B grade_e6.py {specified,external,known} RUNS HELD_DIR OUT")
    try:
        main(sys.argv[1], *map(Path, sys.argv[2:]))
    except Exception:
        sys.exit("grading failed, check E5 tag, input integrity and unused output path")
