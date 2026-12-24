"""Offline E40 product replay and measurement consistency. No production imports.

The summary carries observations, not a machine clock or an authorization log.
Without an explicit held directory the twelve E9 hidden checks are receipt-only.
"""
import json
from pathlib import Path
import re
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from grade_papers import digest, parse, read, require
import audit_qualification
import grade_e9 as pins
import grade_e12
import grade_e17
import grade_e18

require(digest(read(pins.ROOT/"grade_e6.py")) == pins.GRADER)
import grade_e6

RECORDS = pins.ROOT/"records/e40"
MODEL = ("east", "grove", "jetty")
TABLE = {"orchard": ("metrics", grade_e12, ".csv"),
         "museum": ("selection", grade_e17, ".csv"),
         "flora": ("investigation", grade_e18, ".zip")}
ASSET = "departures"
TASKS = (*MODEL, *TABLE, ASSET)
COUNTERS = ("calls", "input_tokens", "output_tokens", "tools", "rework")
COSTS = ("preflight", "production", "download", "independent", "scripted_reviews")
ROW = {"task", "profile", "lane", "attachment", "request_sha256", "seconds", "wait_ns", "active_ns",
       "response_ns", "margin_ns", "expired_in_queue", "status", "delivered", "terminal_event",
       "package", "manifest", "client_accepted", "grade", *COUNTERS}


def equal(a, b):
    # Make e.g. booleans in place of integers fail, even for zero counts.
    def canonical(x):
        return json.dumps(x, sort_keys=True, allow_nan=False)
    require(canonical(a) == canonical(b))


def inputs(row):
    key = row["task"]
    if key in TABLE:
        profile, judge, extension = TABLE[key]
        src = judge.PUBLIC/(key+extension)
        expected, request = judge.INPUTS[key], judge.ORDERS[key]
        require(digest(read(src)) == expected)
        seconds = 30
    else:
        profile = "software"
        if key == ASSET:
            src = pins.ROOT/"examples/e38/departures.json"
            expected, seconds = "b4c273876338124894811c64c6ea72313ac0717c52d96101ae2dc0bd0fcf5d6e", 180
        else:
            src = pins.PUBLIC/(key+".json")
            expected, seconds = pins.PUBLIC_HASHES[key], 480
        raw = read(src)
        require(digest(raw) == expected)
        request = parse(raw)["request"]
    equal([row["attachment"], row["request_sha256"], row["profile"], row["seconds"]],
          [expected, digest(request.encode()), profile, seconds])
    return src


def software(row, src, blob, held):
    worker = pins.ROOT/grade_e6.WORKER
    require(digest(read(worker)) == pins.WORKER)
    api = parse(read(src))["interface"]
    code = grade_e6.solution(blob)

    def check(tests):
        fn = dict(name=api["name"], args=api["args"], spec=api["spec"], uses=[], tests=tests)
        return grade_e6.check(worker, True, code, [fn])

    require(len(api["tests"]) == 4)
    equal([row["public"], row["public_checked"]], check(api["tests"]))
    key = row["task"]
    if held is not None:
        metadata, private = read(held.parent/"grading.json"), read(held/(key+".json"))
        require(digest(metadata) == pins.PINS and digest(private) == parse(metadata)[key])
        suite = parse(private)[api["name"]]
        require(len(suite) == 12)
        equal([row["held"], row["held_checked"]], check(suite))
    require(row["held"] in ("Pass", "Fail", "Inconclusive") and type(row["held_checked"]) is int
            and 0 <= row["held_checked"] <= 12 and (row["held"] != "Pass" or row["held_checked"] == 12))
    outcomes = {row["public"], row["held"]}
    if "Fail" in outcomes:
        return "Fail"
    return "Pass" if outcomes == {"Pass"} else "Inconclusive"


def acceptance(row, folder, held):
    key = row["task"]
    src = inputs(row)
    extra = {"public", "held", "public_checked", "held_checked"} if row["delivered"] and key in MODEL else set()
    require(row.keys() == ROW | extra)
    if not row["delivered"]:
        require(row["package"] is None)
        return "NotRun"
    blob = read(folder/(key+".zip"))
    require(digest(blob) == row["package"])
    if key in MODEL:
        return software(row, src, blob, held)
    if key == ASSET:
        ok = blob == read(audit_qualification.RECORDS/"departures.zip")
    elif key == "orchard":
        ok = grade_e12.product(blob) == grade_e12.EXPECTED[key]
    else:
        judge = TABLE[key][1]
        try:
            ok = judge.check(key, src, judge.ORDERS[key], blob)
        except ValueError:
            ok = False
    return "Pass" if ok else "Fail"


def counters(row, burst, mode):
    task, status = row["task"], row["status"]
    require(status in ("Delivered", "Blocked", "Exhausted")
            and row["delivered"] is (status == "Delivered")
            and row["lane"] == ("sheets" if mode == "lanes" and task not in MODEL else "main"))
    wait, active, response, margin = (row[k+"_ns"] for k in ("wait", "active", "response", "margin"))
    # Until uses epoch seconds at enqueue, slightly before the GO journal timestamp.
    require(all(type(n) is int for n in (wait, active, response, margin))
            and wait >= 0 and active > 0 and response == wait + active
            and -1000 <= row["seconds"]*10**9 - (response+margin) <= burst+1000)
    expired = active+margin <= 0
    require(row["expired_in_queue"] is expired)
    if row["terminal_event"] == "interlock":
        require(not row["delivered"] and row["manifest"] is None and (not expired or status == "Exhausted"))
        equal([row[k] for k in COUNTERS], [0 if expired else None]*len(COUNTERS))
        return
    require(row["terminal_event"] == "production" and not expired and margin >= 0
            and re.fullmatch("[0-9a-f]{64}", row["manifest"]))
    require(all(type(row[k]) is int and row[k] >= 0 for k in COUNTERS))
    if task in TABLE:
        require(0 < row["calls"] <= 256 and row["input_tokens"] == row["output_tokens"] == row["tools"] == 0)
    elif task == ASSET:
        require(row["calls"] == row["input_tokens"] == row["output_tokens"] == 0
                and row["tools"] <= 2 and (not row["delivered"] or row["tools"] == 2))
    else:
        require(row["calls"] <= 6 and row["tools"] <= 10 and row["output_tokens"] <= 1800
                and row["input_tokens"]+row["output_tokens"] <= 10000
                and (not row["delivered"] or (row["calls"] >= 1 and row["tools"] >= 2)))


def stats(rows):
    counts = {k: None if any(r[k] is None for r in rows) else sum(r[k] for r in rows) for k in COUNTERS}
    return dict(orders=len(rows), delivered=sum(r["delivered"] for r in rows),
                good=sum(r["grade"] == "Pass" for r in rows), escaped=sum(r["grade"] == "Fail" for r in rows),
                inconclusive=sum(r["grade"] == "Inconclusive" for r in rows),
                queued_out=sum(r["expired_in_queue"] for r in rows), **counts)


def timing(report):
    rows, costs, burst = report["rows"], report["costs"], report["go_burst_ns"]
    require(costs.keys() == set(COSTS) | {"end_to_end"})
    for entry in costs.values():
        require(entry.keys() == {"cpu_ns", "wall_ns"} and all(type(x) is int and x >= 0 for x in entry.values())
                and entry["wall_ns"] > 0)
    end = costs["end_to_end"]
    require(all(end[k] >= sum(costs[stage][k] for stage in COSTS) for k in end)
            and end["cpu_ns"] <= 4*end["wall_ns"]+10_000_000)
    production = costs["production"]["wall_ns"]
    require(type(burst) is int and 0 < burst <= production and max(r["response_ns"] for r in rows) <= production)
    # Arrival offsets are unpublished but all lie in the measured GO interval.
    for lane in ("main", "sheets"):
        serial = [r for r in rows if r["lane"] == lane]
        require(sum(r["active_ns"] for r in serial) <= production)
        offset = 0
        for a, b in zip(serial, serial[1:]):
            offset += max(0, a["response_ns"]-b["wait_ns"])
            require(offset <= burst)
    equal(report["good_per_hour"], {k: report["total"]["good"]*3.6e12/costs[k]["wall_ns"]
                                    for k in ("production", "end_to_end")})


def arm(root, mode, held):
    products = root/"products"
    require(all(p.is_dir() and not p.is_symlink() for p in (root, products))
            and {p.name for p in root.iterdir()} == {"products", "summary.json"})
    report = parse(read(root/"summary.json"))
    rows = report["rows"]
    require([r["task"] for r in rows] == list(TASKS))
    expected = {r["task"]+".zip" for r in rows if r["delivered"]}
    require({p.name for p in products.iterdir()} == expected)
    for row in rows:
        counters(row, report["go_burst_ns"], mode)
        verdict = acceptance(row, products, held)
        require(row["grade"] == verdict and row["client_accepted"] is (verdict == "Pass"))
    total = stats(rows)
    equal(report, dict(protocol="lanes/1", mode=mode, cpu_affinity_count=4, model="q40", inference_slots=1,
                       go_burst_ns=report["go_burst_ns"], costs=report["costs"], total=total,
                       software=stats(rows[:3]), sheets=stats(rows[3:6]), asset=stats(rows[6:]),
                       good_per_hour=report["good_per_hour"], scripted_go=7, scripted_reviews=total["good"],
                       actual_human_interventions=0, rows=rows))
    timing(report)
    return report


def audit(held=None):
    if held is not None:
        require(held.is_dir() and not held.is_symlink())
    require(audit_qualification.audit()["accepted"] == 2)
    data = {m: arm(RECORDS/m, m, held) for m in ("fifo", "lanes")}
    old, new = data.values()
    identical = []
    for a, b in zip(old["rows"], new["rows"], strict=True):
        require(all(a[k] == b[k] for k in ("task", "attachment", "request_sha256", "profile", "seconds")))
        if a["delivered"] and a["package"] == b["package"]:
            identical.append(a["task"])
            if a["task"] in MODEL and "Inconclusive" not in (a["held"], b["held"]):
                require((a["held"], a["held_checked"]) == (b["held"], b["held_checked"]))
    good, before = new["total"]["good"], old["total"]["good"]
    cost = new["costs"]["end_to_end"]
    base = old["costs"]["end_to_end"]
    measured = dict(more_good=good > before, faster=good*base["wall_ns"] > before*cost["wall_ns"],
                    maintain_software=new["software"]["good"] >= old["software"]["good"],
                    no_escapes=new["total"]["escaped"] == 0,
                    conclusive=new["total"]["inconclusive"] == 0,
                    cpu_per_good=before > 0 and good > 0 and cost["cpu_ns"]*before <= base["cpu_ns"]*good)
    result = dict(held="regraded" if held is not None else "receipt only", identical_deliveries=identical,
                  measured=measured, measured_pass=all(measured.values()))
    for mode, row in data.items():
        stats_all = row["total"]
        running = row["costs"]["end_to_end"]
        # Table calls count equipment operations. They are not inference calls.
        result[mode] = dict(good=stats_all["good"], queued_out=stats_all["queued_out"],
                            model_calls=row["software"]["calls"], table_calls=row["sheets"]["calls"],
                            input_tokens=stats_all["input_tokens"], output_tokens=stats_all["output_tokens"],
                            wall_ns=running["wall_ns"], cpu_ns=running["cpu_ns"],
                            good_per_hour=row["good_per_hour"]["end_to_end"],
                            cpu_s_per_good=running["cpu_ns"]/1e9/stats_all["good"] if stats_all["good"] else None)
    return result


if __name__ == "__main__":
    if len(sys.argv) > 2:
        sys.exit("usage: python3 -I -B audit_lanes.py [private/e9/held]")
    try:
        print(json.dumps(audit(Path(sys.argv[1]) if len(sys.argv) == 2 else None), sort_keys=True, indent=2))
    except Exception:
        sys.exit("E40 audit failed: check cohort, timing, meter, products and grade receipts")
