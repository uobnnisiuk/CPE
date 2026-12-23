"""Replay sealed E6 orders in a trusted full clone, without a model or held cases."""
import importlib
import importlib.util
import io
from itertools import count
import json
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from zipfile import ZipFile

from audit_e4 import check, h, v
from audit_e5 import accept, exposure
import grade_e6 as grader
from results_e6 import ARMS, ORDERS


ROOT = Path(__file__).resolve().parent
_LOADS = count()
BASE = "b8c09f8b150ae766eae4470b54a19b80334b0940"
RELEASE = "90c0263d6116d220c9319d2d8362327e2c32336b"
PILOT = "569f430458116b54e7b3dc58ac907af1c341f888"
CANDIDATE = "31b951a411f0d300bf643c1d14d29fde4c705784"


def archive(suite):
    with ZipFile(ROOT / "records/e6" / (suite + ".zip")) as z:
        items = {i.filename: z.read(i) for i in z.infolist()}
        check(len(items) == len(z.infolist()), "duplicate archive entry")
        return items


def ledger(items, prefix):
    files = {k[len(prefix):]: items.pop(k) for k in tuple(items) if k.startswith(prefix)}
    check(all(Path(k).name == k and k not in ("", ".", "..") for k in files), "ledger name")
    return files


def freeze(root, ref):
    """Load a controller from a trusted revision fixed independently of the ledgers."""
    dest = root / ("frozen_" + ref)
    # The same revision may be audited again after the first temporary
    # source tree was removed. Never reuse its cached child modules.
    package = f"frozen_{ref}_{next(_LOADS)}"
    data = subprocess.check_output(["git", "archive", ref, "cpe"], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(data)) as source:
        source.extractall(dest, filter="data")
    spec = importlib.util.spec_from_file_location(package, dest / "cpe/__init__.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[package] = module
    spec.loader.exec_module(module)
    line = package + ".generative."
    control = importlib.import_module(package + ".plant")
    return SimpleNamespace(ref=ref, runtime=importlib.import_module(line + "runtime"),
                           verify=importlib.import_module(line + "verify").verify,
                           profile=importlib.import_module(line + "llama").PROFILE,
                           worker=dest / grader.WORKER, plant=control.Plant(dest / "replay"))


class Transcript:
    """Supply a response only to its original prompt and generation budget."""
    def __init__(self, profile, usage):
        self.profile = profile
        self.calls = iter(usage)

    def count(self, message, timeout):
        self.call = next(self.calls)
        check(self.call["message"] == message, "different generation context")
        return self.call["count"]

    def generate(self, message, limit, seed, timeout):
        check((message, limit, seed) == (self.call["message"], self.call["maximum"],
                                        self.call["seed"]), "different model request")
        return self.call["response"]


def untimed(files):
    """Validate the time-dependent hashes, then compare everything except timing."""
    summary, decision = (json.loads(files[k + ".json"]) for k in ("summary", "decision"))
    check(decision.pop("summary") == v(summary), "decision reference")
    events = list(map(json.loads, files["events.jsonl"].splitlines()))
    for event in events:
        kind, d = event["event"], event["details"]
        if kind in ("Inference", "Tested"):
            d.pop("elapsed_ns")
        elif kind in ("summary", "decision"):
            check(d.pop("sha256") == h(files[kind + ".json"]), "object reference")
        elif kind == "outcome":
            check(d.pop("summary") == v(summary), "outcome reference")
    for field in ("inference_ns", "test_ns"):
        summary.pop(field)
    derived = {"manifest.json", "events.jsonl", "summary.json", "decision.json"}
    return v([events, summary, decision]), {k: b for k, b in files.items() if k not in derived}


def costs(line, files, stats, planning, row, score):
    name = row["run"]
    accept(files, score, direct=False)
    check(row == dict(stats, run=name, elapsed_ns=row["elapsed_ns"], plan_ns=row["plan_ns"],
                      delivery=json.loads(files["manifest.json"]).get("delivery.zip"))
          and row["status"] == score["status"] and row["task"] == score["task"]
          and score["delivered"] is (row["status"] == "Delivered"), name + " trial binding")
    plan = sum(c["elapsed_ns"] for c in planning)
    work = row["inference_ns"] - plan + row["test_ns"]
    check(all(type(t) is int and t > 0 for t in (row["plan_ns"], row["elapsed_ns"], score["elapsed_ns"]))
          and plan <= row["plan_ns"] and row["plan_ns"] + work <= row["elapsed_ns"]
          <= line.runtime.LIMITS["seconds"] * 10**9, name + " cost")


def replay(line, route, path, attachment, files, trial=None):
    name = path.name
    stats = json.loads(files["summary.json"])
    check(stats["profile"] == v(line.profile) and stats["attachment"] == h(attachment.read_bytes())
          and stats["task"] == attachment.stem, name + " inputs")
    events = list(map(json.loads, files["events.jsonl"].splitlines()))
    calls, tests = exposure(events, stats, {}, stats["seed"])
    planning = [c for c in calls if c["node"] == "plan"]
    check(len(planning) == stats["plan_calls"] <= 2 and
          bool(planning) == (route in ("e5", "partition")) and not stats["intervention"]
          and all(type(c["elapsed_ns"]) is int and c["elapsed_ns"] > 0 for c in calls + tests)
          and all(c["state"] == "ok" for c in calls), name + " inference")
    if trial is not None:
        costs(line, files, stats, planning, *trial)
    delivered = stats["status"] == "Delivered"
    if not delivered:
        check({"delivery.zip", "gate.json", "permit.json"}.isdisjoint(files)
              and all(e["event"] not in ("gate", "ProductAccepted", "permit", "Permitted", "Delivered")
                      and e["to"] != "Dispatch" and e["sender"] != "Dispatch" for e in events),
              name + " failed run escaped quarantine")

    # Regenerate the entire public trace, including rejected plans and failed runs.
    request = json.loads(attachment.read_bytes())["request"]
    options = {} if route == "e5" else dict(route=route)
    model = Transcript(line.profile, calls)
    line.runtime.submit(line.plant, name, request, attachment, model, stats["seed"], **options)
    actual = {p.name: p.read_bytes() for p in line.plant.lookup(name).iterdir()}
    check(untimed(actual) == untimed(files), name + " replay drift")
    if delivered:
        path.mkdir(parents=True)
        for key, data in files.items():
            (path / key).write_bytes(data)
        check(line.verify(path, attachment, request) == dict(run=name, status="Verified",
              package=h(files["delivery.zip"])), name + " delivery replay")


def public_grade(worker, external, attachment, files, score, pins):
    task = attachment.stem
    check(pins.setdefault(task, score["private_hash"]) == score["private_hash"], "held revision")
    order = json.loads(attachment.read_bytes())
    if external:
        api = order["interface"]
        functions = [dict(name=api["name"], args=api["args"], spec=api["spec"],
                          tests=api["tests"], uses=[])]
    else:
        functions = order["functions"]
    final = grader.solution(files["delivery.zip"]) if score["delivered"] else None
    for prefix, code in (("first_", files.get("first.py")), ("", final)):
        public, private = prefix + "public", prefix + "private"
        check(grader.check(worker, external, code, functions) ==
              (score[public], score[public + "_checked"]), task + " public result")
        n = score[private + "_checked"]
        check(type(n) is int and n >= 0 and (code is not None or n == 0)
              and (score[private] != "Pass" or n >= 5 * len(functions)), task + " held coverage")


def review(root, suite, base, candidate, pins):
    items = archive(suite)
    external = suite == "external"
    worker = candidate.worker if external else base.worker
    startups = set()
    for route in ARMS[suite]:
        line = base if route == "e5" else candidate
        settings = json.loads(items.pop(route + "/settings.json"))
        startups.add(settings["startup_ns"])
        check(settings["suite"] == suite and settings["route"] == route
              and settings["source"] == line.ref and settings["baseline"] == BASE
              and settings["limits"] == line.runtime.LIMITS == base.runtime.LIMITS
              and settings["profile"] == line.profile == base.profile and settings["startup_ns"] > 0,
              route + " configuration")
        rows = list(map(json.loads, items.pop(route + "/timing.jsonl").splitlines()))
        grades = json.loads(items.pop(route + "/grade.json"))
        names = [f"{route}-{task}-{seed}" for task, seed in ORDERS[suite]]
        check([(r["task"], r["seed"]) for r in rows] == ORDERS[suite]
              and [r["run"] for r in rows] == names and grades.keys() == set(names), "trial coverage")
        for row in rows:
            name = row["run"]
            files = ledger(items, route + "/runs/" + name + "/")
            attachment = grader.PUBLIC[suite] / (row["task"] + ".json")
            replay(line, route, root / "original" / name, attachment, files, (row, grades[name]))
            public_grade(worker, external, attachment, files, grades[name], pins)
            if name == "partition-quartz-71":
                for item in ("g1.json", "g2.json", "g3.json", "instance.json", "events.jsonl"):
                    check((ROOT/"records/e6/example"/item).read_bytes() == files[item], "example copy")
            product = ROOT/"records/e6/products"/(name+".zip")
            check(grades[name]["accepted"] == product.exists() and
                  (not product.exists() or product.read_bytes() == files["delivery.zip"]), "product copy")
        print(suite, route, len(rows), "orders replayed,", sum(g["delivered"] for g in grades.values()),
              "deliveries verified")
    check(not items and len(startups) == 1, "unexpected records or different model startups")


def pilot(root):
    items = archive("pilot")
    replay(freeze(root, PILOT), "partition", root / "original/pilot", ROOT / "examples/e6/pilot.json",
           ledger(items, "pilot/"))
    check(not items, "unexpected pilot records")
    print("pilot verified separately")


def release(root, base, known, fresh):
    items = archive("release")
    line = freeze(root, RELEASE)
    runs = [("known", "known", "release-alpha", "alpha", "e5"),
            ("external", "external", "release-quartz", "quartz", "single"),
            ("external", "split", "release-split", "quartz", "partition")]
    scores = {s: json.loads(items.pop(s+"/grade.json")) for s in ("known", "external")}
    for suite, label, name, task, route in runs:
        submission = json.loads(items.pop(label+"-submission.json"))
        verified = json.loads(items.pop(label+"-verification.json"))
        files = ledger(items, name+"/")
        stats = json.loads(files["summary.json"])
        score = scores[suite].pop(name)
        check(score["accepted"] and stats["seed"] == 71 and
              json.loads(files["g2.json"])["route"] == route, "release evidence")
        pkg = h(files["delivery.zip"])
        if label != "split":
            check(submission.pop("id") == name and submission.pop("startup_ns") > 0
                  and submission.pop("delivery") == "delivery.zip" and submission.pop("sha256") == pkg,
                  "release CLI")
        check(stats == submission and verified == dict(run=name, status="Verified", package=pkg),
              "release proof")
        attachment = grader.PUBLIC[suite]/(task+".json")
        replay(line, route, root/"original"/name, attachment, files)
        accept(files, score, direct=False)
        external = suite == "external"
        public_grade(line.worker if external else base.worker, external, attachment, files, score,
                     fresh if external else known)
    check(not items and not any(scores.values()), "unexpected release records")
    print("release replayed separately, both defaults and explicit partition")


def main():
    known, fresh = {}, {}
    for cohort in ("main", "holdout/bound-v2"):
        prior = json.loads((ROOT / "records/e4" / cohort / "scores.json").read_bytes())
        known.update({row["task"]: row["private_hash"] for row in prior.values()})
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        pilot(root)
        base, candidate = freeze(root, BASE), freeze(root, CANDIDATE)
        check(h(base.worker.read_bytes()) == grader.E5_WORKER, "baseline worker")
        for suite in ARMS:
            review(root, suite, base, candidate, known if suite == "known" else fresh)
        release(root, base, known, fresh)
    check(v(known) == grader.E4_PINS and v(fresh) == grader.E6_PINS, "held set commitments")
    print("PASS public replay, source pins, costs, dispatch and recorded grade consistency")


if __name__ == "__main__":
    main()
