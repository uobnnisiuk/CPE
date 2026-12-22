"""Paired experiment. The fixture driver only submits orders and observes outputs."""
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
from time import perf_counter_ns
from unittest.mock import patch

BASE = "8540af12ef5909913fca28aa7a46982e8c1b91e7"
CASES = {
    "maintenance": ("添付資料をもとに設備保全日報、設備別停止集計、優先度付き保全作業票を作成してください。",
                    "source.zip", "priority"),
    "expense": ("部門別に金額の合計をCSVで作成してください。", "examples/expense.csv", "sum"),
}


def check(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def worker(arm, lot, mode, name):
    # The working directory is a fresh archive of one pinned revision.
    sys.path.insert(0, str(Path.cwd()))
    from cpe.line import cpu
    from cpe.orders import engine, runtime
    from cpe.plant import Plant, audit, decode, read

    request, source, op = CASES[lot]
    plant = Plant()
    options = {}
    injection = nullcontext()

    def fault(*_):
        if mode == "timeout":
            raise TimeoutError
        return [] if op == "priority" else ""

    if mode in ("timeout", "malformed"):
        injection = patch.dict(engine.TOOLS, {op: ("L1", fault)})
    elif mode == "swap":
        options["controls"] = engine.Controls(choose_ready=max,
                                               offline=frozenset({op+"-v1", "multinomial-nb-v1"}))
    with injection:
        t0, c0 = perf_counter_ns(), cpu()
        stats = runtime.submit(plant, name, request, Path(source), **options)
        elapsed, cost = perf_counter_ns()-t0, cpu()-c0
    path = plant.lookup(name)
    manifest = audit(path)
    success = arm == "B" or mode == "normal"
    check(stats["status"] == ("Delivered" if success else "Blocked"), str(stats))
    verify_ns = 0
    events = [decode(r) for r in read(path/"events.jsonl").splitlines()]
    responses = [e for e in events if e["sender"] == "XRI"]
    devices = [e["details"]["device"] for e in responses if e["event"] == op]
    models = [e["details"]["device"] for e in responses if e["event"] == "infer"]
    if success:
        t0 = perf_counter_ns()
        proof = runtime.verify(path, Path(source), request)
        verify_ns = perf_counter_ns()-t0
        check(proof["status"] == "Verified" and proof["package"] == manifest["delivery.zip"]
              and read(path/"delivery.zip") == read(Path("records/e2/runs")/lot/"delivery.zip"),
              "delivery regression")
        check(stats["recoveries"] == int(mode == "timeout")
              and stats["rework"] == int(mode == "malformed")
              and stats["first_pass"] == (mode in ("normal", "swap")), "loop metrics")
        if mode != "normal":
            alternate = {"sum": "ordered-sum-v1", "priority": "interval-priority-v1"}[op]
            check(devices == ([] if mode == "swap" else [op+"-v1"]) + [alternate], "no exchange")
        if mode == "swap":
            check(models == ["indexed-nb-v1"]*2, "no model exchange")
    else:
        check({"delivery.zip", "gate.json", "permit.json"}.isdisjoint(manifest)
              and stats["phase"] == "production" and devices == [op+"-v1"]*(2 if mode == "timeout" else 1),
              "wrong rejection")
    return dict(arm=arm, lot=lot, mode=mode, run=name, status=stats["status"], reason=stats["reason"],
                first=stats["first_pass"], recoveries=stats["recoveries"], rework=stats["rework"],
                calls=stats["calls"], inferences=stats["inferences"], devices=devices, models=models,
                elapsed_ns=elapsed, cpu_ms=round(cost*1000, 3), verify_ns=verify_ns,
                package=manifest.get("delivery.zip"), manifest=sha256(read(path/"manifest.json")).hexdigest())


def archive(target, ref, attachment):
    target.mkdir()
    data = subprocess.check_output(["git", "archive", ref, "cpe", "examples", "records/e2/runs"])
    subprocess.run(["tar", "xf", "-", "-C", target], input=data, check=True)
    shutil.copyfile(attachment, target/"source.zip")


def retain_repeats(directory):
    out = directory/"results"
    rows = json.loads((out/"measurements.json").read_text())["records"]
    with zipfile.ZipFile(out/"repeats.zip", "x") as z:
        for r in rows:
            if r["run"].endswith("-1"):
                continue
            source = directory/r["arm"]/".cpe"/"runs"/r["run"]
            for p in sorted(source.iterdir()):
                z.writestr(zipfile.ZipInfo(r["run"]+"/"+p.name), p.read_bytes(),
                           compress_type=zipfile.ZIP_DEFLATED)


def compare(directory, attachment, revision):
    check(sha256(attachment.read_bytes()).hexdigest() ==
          "a986614d0516e2fcc16707d12a71643618544b0f9081152e2b037978380dafda", "unexpected source")
    candidate = subprocess.check_output(["git", "rev-parse", revision+"^{commit}"], text=True).strip()
    directory.mkdir()
    out = directory/"results"
    (out/"runs").mkdir(parents=True)
    for arm, ref in (("A", BASE), ("B", candidate)):
        archive(directory/arm, ref, attachment)
    records = []
    pair = 0
    for repeat in range(3):
        for mode in ("normal", "timeout", "malformed", "swap"):
            if mode == "swap" and repeat:
                continue
            for lot in CASES:
                arms = "B" if mode == "swap" else ("AB" if (pair + repeat) % 2 == 0 else "BA")
                pair += 1
                for arm in arms:
                    name = f"{arm.lower()}-{lot}-{mode}-{repeat+1}"
                    raw = subprocess.check_output([sys.executable, "-I", "-B", Path(__file__).resolve(),
                                                   "--worker", arm, lot, mode, name], cwd=directory/arm)
                    records.append(json.loads(raw))
                    if repeat == 0:
                        shutil.copytree(directory/arm/".cpe/runs"/name, out/"runs"/name)
    result = dict(baseline=BASE, candidate=candidate, python=sys.version.split()[0],
                  external_services=0, manual_reworks=0, records=records)
    (out/"measurements.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    retain_repeats(directory)
    for arm in ("A", "B"):
        for mode in ("normal", "timeout", "malformed", "swap"):
            rows = [r for r in records if r["arm"] == arm and r["mode"] == mode]
            if rows:
                print(arm, mode, len(rows), sum(r["first"] for r in rows),
                      sum(bool(r["package"]) for r in rows),
                      *(round(sum(r[k] for r in rows)/scale, 3)
                        for k, scale in (("elapsed_ns", 1e6), ("cpu_ms", 1), ("verify_ns", 1e6),
                                         ("calls", 1), ("recoveries", 1), ("rework", 1))))
    print("PASS matched production and exchange")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        print(json.dumps(worker(*sys.argv[2:])))
    elif len(sys.argv) == 4:
        compare(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
    else:
        raise SystemExit("usage: compare_e3.py NEW_DIR SOURCE_ZIP CANDIDATE_REF")
