"""Separate offline acceptance. This process has no interface back to production."""
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import time
import zipfile

WORKER = Path(__file__).resolve().parent/"cpe"/"generative"/"worker.py"


def require(ok):
    if not ok:
        raise ValueError("invalid evidence")


def read(path):
    require(path.is_file() and not path.is_symlink())
    return path.read_bytes()


def hash_bytes(b):
    return sha256(b).hexdigest()


def sealed(path):
    require(path.is_dir() and not path.is_symlink())
    files = {p.name: read(p) for p in path.iterdir()}
    manifest = json.loads(files.pop("manifest.json"))
    require(manifest == {n: hash_bytes(b) for n, b in files.items()})
    return files


def solution(blob):
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        item, = z.infolist()
        require(item.orig_filename == "solution.py" and 0 < item.file_size <= 24000
                and item.compress_type == zipfile.ZIP_STORED)
        return z.read(item)


def check(blob, functions):
    expected = sum(len(f["tests"]) for f in functions)
    payload = json.dumps(dict(source=blob.decode(), functions=functions), allow_nan=False).encode()
    try:
        proc = subprocess.run([sys.executable, "-I", "-B", str(WORKER)], input=payload,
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


def grade(path, public, held, pins):
    start = time.monotonic_ns()
    files = sealed(path)
    meta = json.loads(files["summary.json"])
    task, status = meta["task"], meta["status"]
    require(task in pins and Path(task).name == task and status in ("Delivered", "Blocked", "Exhausted"))
    require(("delivery.zip" in files) == (status == "Delivered"))
    raw = read(public/(task+".json"))
    private = read(held/(task+".json"))
    require(hash_bytes(raw) == meta["attachment"] and hash_bytes(private) == pins[task])
    functions = json.loads(raw)["functions"]
    held_tests = json.loads(private)
    require(held_tests.keys() == {f["name"] for f in functions})
    hidden = [dict(f, tests=held_tests[f["name"]]) for f in functions]
    for f in hidden:
        require(len(f["tests"]) >= 5 and all(set(t) == {"args", "expected"}
                and len(t["args"]) == len(f["args"]) for t in f["tests"]))
    record = dict(task=task, status=status, delivered=status == "Delivered",
                  private_hash=pins[task], manifest=hash_bytes(read(path/"manifest.json")))
    for prefix, blob in [("first_", files.get("first.py")),
                         ("", solution(files["delivery.zip"]) if record["delivered"] else None)]:
        for key, suite in (("public", functions), ("private", hidden)):
            verdict, checked = check(blob, suite) if blob is not None else ("NotRun", 0)
            record[prefix+key] = verdict
            record[prefix+key+"_checked"] = checked
        record["first" if prefix else "accepted"] = all(
            record[prefix+k] == "Pass" for k in ("public", "private"))
    record["false_accept"] = record["delivered"] and "Fail" in (record["public"], record["private"])
    record["inconclusive"] = any(v == "Inconclusive" for v in record.values())
    record["elapsed_ns"] = time.monotonic_ns()-start
    return record


def main(public, held, runs, output):
    require(all(p.is_dir() and not p.is_symlink() and not output.resolve().is_relative_to(p.resolve())
                for p in (public, held, runs)))
    raw = read(held.parent/"grading.json")
    require(hash_bytes(raw) == "c38543dc37b694d55cf6fcfcc4227736d39663fd31f3784f19a0b6244cb6cc8a")
    scores = {p.name: grade(p, public, held, json.loads(raw)) for p in sorted(runs.iterdir())}
    require(scores)
    with output.open("x") as stream:
        json.dump(scores, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print("graded", len(scores), "inconclusive", sum(v["inconclusive"] for v in scores.values()))


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("usage: python3 -I -B grade_e4.py PUBLIC_DIR HELD_DIR RUNS_DIR OUT_JSON")
    try:
        main(*map(Path, sys.argv[1:]))
    except Exception:
        sys.exit("grading failed; check input integrity and unused output path")
