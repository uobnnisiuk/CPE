"""Replay E7 from public records and frozen controllers. No model or held cases."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from audit_e4 import check, h, v
from audit_e5 import exposure
from audit_e6 import Transcript, costs, freeze, ledger, public_grade, untimed
import grade_e7 as grader
from results_e7 import ROUTES, TASKS


ROOT = Path(__file__).resolve().parent
RECORDS = ROOT / "records/e7"
CANDIDATE = "8fc2e9715d58b5e381d6780dfe31bec87d27c505"
OPTIONS = dict(standard={}, field=dict(optimizer="field"), edit=dict(harness="aider"),
               serial={}, networkx=dict(graph="networkx"))


def replay(line, name, attachment, route, calls, **options):
    model = Transcript(line.profile, calls)
    request = json.loads(attachment.read_bytes())["request"]
    line.runtime.submit(line.plant, name, request, attachment, model, 71, route=route, **options)
    check(next(model.calls, None) is None, name + " unused responses")
    return {p.name: p.read_bytes() for p in line.plant.lookup(name).iterdir()}


def behavior(files, *, legacy=True):
    """Compare both controllers at the work, generation and inspection boundaries."""
    stats = json.loads(files["summary.json"])
    stats.pop("inference_ns")
    stats.pop("test_ns")
    plan = json.loads(files.get("g2.json", b"{}"))
    plan.pop("g1", None)  # Different controller source hashes.
    if legacy:
        plan.pop("plugins", None)
    trace = []
    for event in map(json.loads, files["events.jsonl"].splitlines()):
        kind, detail = event["event"], event["details"]
        if kind not in ("PluginSet", "PlanRejected", "work", "Inference", "Generated", "Tested", "Assessment",
                        "Defect", "Repair", "Escalate", "StageAccepted", "Composed", "Inspected",
                        "interlock", "Delivered"):
            continue
        if kind in ("Inference", "Tested"):
            detail.pop("elapsed_ns")
        if legacy and kind == "PluginSet":
            continue
        if legacy and kind in ("Tested", "Defect"):
            detail["result"].pop("cells", None)
        if legacy and kind == "Generated":
            check(detail.pop("edit", "none") == "none", "edit in control arm")
        trace.append((kind, event["channel"], event["sender"], event["to"], detail))
    return v([stats, plan, trace]), files.get("first.py"), files.get("delivery.zip")


def audit_run(root, base, line, choice, arm, files, row, score, pins):
    name, route = row["run"], ROUTES[arm]
    attachment = grader.PUBLIC / (row["task"] + ".json")
    stats = line.runtime.decode(files["summary.json"])
    check(stats["profile"] == v(line.profile) and stats["attachment"] == h(attachment.read_bytes())
          and stats["task"] == attachment.stem and stats["seed"] == 71, name + " inputs")
    events = list(map(line.runtime.decode, files["events.jsonl"].splitlines()))
    calls, tests = exposure(events, stats, {}, 71)
    planning = [c for c in calls if c["node"] == "plan"]
    check(len(planning) == stats["plan_calls"] <= 2 and bool(planning) == (route == "partition")
          and not stats["intervention"] and all(c["state"] == "ok" for c in calls)
          and all(type(c["elapsed_ns"]) is int and c["elapsed_ns"] > 0 for c in calls + tests),
          name + " equipment usage")
    costs(line, files, stats, planning, row, score)
    actual = replay(line, name, attachment, route, calls, selection=choice)
    check(untimed(actual) == untimed(files), name + " E7 replay drift")
    if arm in ("standard", "serial"):
        prior = replay(base, name, attachment, route, calls)
        check(behavior(prior) == behavior(files), name + " E6 behavior drift")

    if score["delivered"]:
        path = root / "original" / name
        path.mkdir(parents=True)
        for key, data in files.items():
            (path / key).write_bytes(data)
        request = json.loads(attachment.read_bytes())["request"]
        check(line.verify(path, attachment, request) == dict(run=name, status="Verified",
              package=h(files["delivery.zip"])), name + " approval chain")
    else:
        check({"delivery.zip", "permit.json", "gate.json"}.isdisjoint(files) and
              all("Dispatch" not in (e["sender"], e["to"]) and
                  e["event"] not in ("ProductAccepted", "Permitted", "Delivered") for e in events),
              name + " failed run escaped quarantine")

    public_grade(base.worker, True, attachment, files, score, pins)
    for key in ("first_private", "private"):
        n = score[key + "_checked"]
        check(n <= 10 and (score[key] != "Pass" or n == 10), name + " held coverage")
    if score["accepted"]:
        product = RECORDS / "products" / (name + ".zip")
        check(not product.is_symlink() and product.read_bytes() == files["delivery.zip"],
              name + " product copy")


def review(root, base, line):
    with ZipFile(RECORDS / "comparison.zip") as archive:
        items = {i.filename: archive.read(i) for i in archive.infolist()}
        check(len(items) == len(archive.infolist()), "duplicate archive entry")
    decode = line.runtime.decode
    plugins = line.runtime.plugins
    startups, products, pins = set(), set(), {}
    for arm, route in ROUTES.items():
        choice = plugins.Selection(**OPTIONS[arm])
        settings = decode(items.pop(arm + "/settings.json"))
        startup = settings["startup_ns"]
        check(settings["arm"] == arm and settings["suite"] == "external" and settings["route"] == route
              and settings["source"] == line.ref and settings["baseline"] == base.ref
              and settings["limits"] == line.runtime.LIMITS == base.runtime.LIMITS
              and settings["profile"] == line.profile == base.profile
              and settings["plugins"] == plugins.manifest(choice) and type(startup) is int and startup > 0,
              arm + " configuration")
        startups.add(startup)
        rows = list(map(decode, items.pop(arm + "/timing.jsonl").splitlines()))
        grades = decode(items.pop(arm + "/grade.json"))
        names = [f"{arm}-{task}-71" for task in TASKS]
        check(tuple(r["task"] for r in rows) == TASKS and [r["run"] for r in rows] == names
              and grades.keys() == set(names), arm + " trial coverage")
        for row in rows:
            name = row["run"]
            files = ledger(items, arm + "/runs/" + name + "/")
            audit_run(root, base, line, choice, arm, files, row, grades[name], pins)
            if grades[name]["accepted"]:
                products.add(name + ".zip")
        print(arm, len(rows), "orders replayed,", sum(g["delivered"] for g in grades.values()),
              "deliveries verified" + (" (also matched E6)" if arm in ("standard", "serial") else ""))
    check(not items and len(startups) == 1, "unexpected records or different model startups")
    check(v(pins) == grader.PINS, "held set commitment")
    check(products == {p.name for p in (RECORDS / "products").glob("*")}, "product inventory")


def main():
    tag = subprocess.check_output(["git", "rev-parse", "refs/tags/cpe-e6-v1^{commit}"], cwd=ROOT)
    check(tag.decode().strip() == grader.BASE, "E6 revision")
    for task in TASKS:
        path = grader.PUBLIC / (task + ".json")
        original = subprocess.check_output(["git", "show", CANDIDATE + ":" + str(path.relative_to(ROOT))],
                                           cwd=ROOT)
        check(original == path.read_bytes(), task + " attachment revision")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        base, line = freeze(root, grader.BASE), freeze(root, CANDIDATE)
        check(h(base.worker.read_bytes()) == grader.WORKER, "E6 worker revision")
        review(root, base, line)
    print("PASS frozen E7 replay, E6 controls, costs, deliveries, public grades and held grade consistency")


if __name__ == "__main__":
    main()
