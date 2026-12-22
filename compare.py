"""Rebuild A and B from this repository, then apply the pre-registered rule."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

BASE = "cpe-starter-v1"
LOTS = ("pilot", "ops", "version")
PY = sys.executable


def git(*args):
    return subprocess.check_output(["git", *args])


def read(path):
    return json.loads(path.read_bytes())


def write(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")


def extract(rev, root):
    tree = git("archive", rev, "cpe", "tests", "examples", "verify.py")
    with tarfile.open(fileobj=io.BytesIO(tree)) as tar:
        tar.extractall(root, filter="data")


def cpu_ms():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return 1000 * (usage.ru_utime + usage.ru_stime)


def produce(root, batch, arm, out):
    name = arm.lower() + "-" + batch
    inputs = [f"examples/{batch}.json", f"examples/{batch}.gold.json"]
    args = ["-B", "-m", "cpe", "run", name, *inputs]
    if arm == "B":
        args += ["--strategy", "coverage"]
    before = cpu_ms()
    start = time.perf_counter_ns()
    proc = subprocess.run([PY, *args], cwd=root, capture_output=True, timeout=40)
    elapsed = time.perf_counter_ns() - start
    cpu = cpu_ms() - before
    path = root / ".cpe" / "runs" / name
    dest = out / name
    shutil.copytree(path, dest)
    summary = read(dest / "summary.json")
    checks = read(dest / "evidence.json")["checks"] if (dest / "evidence.json").exists() else []
    start = time.perf_counter_ns()
    qa = subprocess.run([PY, "-I", "-B", "verify.py", str(dest.resolve()), *inputs],
                        cwd=root, capture_output=True, timeout=15)
    audit_ns = time.perf_counter_ns() - start
    good = proc.returncode == qa.returncode == 0 and summary["status"] == "Delivered"
    manifest = read(dest / "manifest.json")
    return dict(arm=arm, batch=batch, args=args, wall_ns=elapsed, process_cpu_ms=round(cpu, 3),
                audit_ns=audit_ns, independent=(qa.stdout+qa.stderr).decode().strip(),
                rc=proc.returncode, verified=good, inspections=len(checks),
                critical=int((dest / "delivery.json").exists() and not good),
                g1=manifest.get("g1.json"), product=manifest.get("delivery.json"), **summary)


def totals(rows):
    return {k: sum(r[k] for r in rows) for k in (
        "verified", "critical", "first_pass", "intervention", "defects", "rework",
        "recoveries", "calls", "inferences", "characters", "inspections",
        "wall_ns", "process_cpu_ms", "audit_ns")}


def paired(rows, batches):
    for batch in batches:
        pair = [r for r in rows if r["batch"] == batch]
        if (len(pair) != 2 or {r["arm"] for r in pair} != {"A", "B"}
                or any(not r["verified"] or r["critical"] or r["intervention"] for r in pair)
                or any(not pair[0][k] or pair[0][k] != pair[1][k] for k in ("product", "g1"))):
            return False
    return True


def judge(rows):
    a, b = (totals([r for r in rows if r["arm"] == arm]) for arm in "AB")
    return dict(A=a, B=b, approved=(
        paired(rows, LOTS) and b["recoveries"] <= a["recoveries"]
        and all(b[k] < a[k] for k in ("rework", "inferences"))
        and b["characters"] <= a["characters"]
        and all(b[k] <= 1.25*a[k] for k in ("wall_ns", "process_cpu_ms"))))


def conduct(out, temp, ref):
    out.mkdir()
    revisions = {arm: git("rev-parse", rev + "^{commit}").decode().strip()
                 for arm, rev in (("A", BASE), ("B", ref))}
    roots = {arm: temp / arm for arm in revisions}
    for arm, root in roots.items():
        extract(revisions[arm], root)
    for item in ("verify.py", "cpe/plant.py", "cpe/quality.py", "cpe/inspector.py",
                 "cpe/equipment.py", "cpe/training.json", "cpe/meta.py"):
        if (roots["A"]/item).read_bytes() != (roots["B"]/item).read_bytes():
            raise SystemExit("protected file changed " + item)
    shutil.copytree(roots["B"] / "examples", roots["A"] / "examples", dirs_exist_ok=True)
    write(out / "conditions.json", dict(revisions=revisions, python=sys.version.split()[0],
          protocol=hashlib.sha256(git("show", revisions["B"] + ":docs/experiment.md")).hexdigest()))
    for arm, root in roots.items():
        with (out / (arm + "-tests.log")).open("xb") as log:
            subprocess.run([PY, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
                           cwd=root, stdout=log, stderr=subprocess.STDOUT, check=True)
    rows = [produce(roots[arm], batch, arm, out)
            for batch, seq in zip(LOTS, ("AB", "BA", "AB"), strict=True) for arm in seq]
    write(out / "pairs.json", rows)
    decision = judge(rows)
    write(out / "decision.json", decision)
    outcome = dict(adopt=False, default="title-first")
    if decision["approved"]:
        canary = [produce(roots[arm], "next", arm, out) for arm in "AB"]
        write(out / "canary.json", canary)
        outcome["adopt"] = paired(canary, ["next"]) and all(
            canary[1][k] <= canary[0][k] for k in ("rework", "calls", "recoveries"))
    write(out / "outcome.json", outcome)
    print(json.dumps([decision, outcome], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path, help="new directory")
    parser.add_argument("--candidate", default="HEAD", help="trusted local implementation commit")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        conduct(args.output, Path(work), args.candidate)
