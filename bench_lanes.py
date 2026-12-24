"""One predeclared seven-order burst in one NEW isolated installation.

Run with -I -B and the provisioned E9_Q40 and E4_SERVER. Use identical taskset
masks and a fresh directory per arm. Only summary.json is for publication.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
from time import monotonic_ns


ROOT = next(p for p in Path(__file__).resolve().parents if (p/"cpe_front/service.py").is_file())
sys.path.insert(0, str(ROOT))
SOFTWARE = ("east", "grove", "jetty")
SHEETS = {"orchard": "metrics", "museum": "selection", "flora": "investigation"}
ASSET = "departures"
TASKS = (*SOFTWARE, *SHEETS, ASSET)
CLIENT = ("alice", "client")  # synthetic operating role via Service, never a direct DB mutation
COUNTERS = ("calls", "input_tokens", "output_tokens", "tools", "rework")


def require(ok):
    if not ok:
        raise ValueError("unexpected input, authorization or ledger evidence")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def mark():
    # One process-wide measurement, not the sum of overlapping per-job meters.
    cpu = [resource.getrusage(kind) for kind in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
    return monotonic_ns(), round(sum(c.ru_utime+c.ru_stime for c in cpu)*1e9)


def span(before):
    t, c = mark()
    return {"wall_ns": t-before[0], "cpu_ns": c-before[1]}


def act(app, item, op, **fields):
    body = dict(v=1, op=op, **fields)
    if item is not None:
        body.update({k: item[k] for k in ("id", "rev", "pin")})
    return app.action(*CLIENT, body)["case"]


def prepare(app, key):
    item = act(app, None, "new")
    if key in SOFTWARE or key == ASSET:
        source = ROOT/("examples/e38" if key == ASSET else "examples/e9/final")/(key+".json")
        data = source.read_bytes()
        request = json.loads(data)["request"]
        item = act(app, item, "upload", filename=source.name, data=base64.b64encode(data).decode("ascii"))
        fields = dict(request=request, goal=request, seconds=180 if key == ASSET else 480)
    else:
        item = act(app, item, "sample", sample=SHEETS[key])
        fields = dict(seconds=30)
    item = act(app, item, "save", fields=fields)
    item = act(app, item, "check")
    require(item["status"] == "Ready" and item["check"]["profile"] == SHEETS.get(key, "software"))
    return item


def observe(app, key, ident, lanes):
    with app.log.transaction():
        item = app.log.get(ident)
        records = app.log.history(ident)
    run, = item["runs"]
    result = run["result"]
    require(item["status"] == result["status"] and item["status"] in ("Delivered", "Exhausted", "Blocked"))
    require(run["lane"] == ("sheets" if key not in SOFTWARE and lanes else "main"))
    go, = [x["at"] for x in records if x["action"] == "go"]
    start, = [x["at"] for x in records if x["action"] == "start"]
    end, = [x["at"] for x in records if x["action"] in ("interlock", "production")]
    require(go <= start <= end)
    until = round(run["until"]*1e9)
    expired = start >= until and item["status"] == "Exhausted"
    draft = item["contract"]["draft"]
    return dict(task=key, profile=item["check"]["profile"], lane=run["lane"],
                attachment=draft["attachment"]["sha256"], request_sha256=digest(draft["request"].encode()),
                seconds=draft["seconds"], wait_ns=start-go, active_ns=end-start, response_ns=end-go,
                margin_ns=until-end, expired_in_queue=expired, status=item["status"],
                delivered=item["status"] == "Delivered", terminal_event=records[-1]["action"],
                package=result.get("sha256"), manifest=result.get("manifest"),
                **{k: result.get(k, 0 if expired else None) for k in COUNTERS})


def retrieve(app, ident, row, destination):
    from cpe.plant import Halt
    try:
        _, blob = app.download(*CLIENT, ident, 1)
    except Halt:
        require(not row["delivered"])
        return None
    require(row["delivered"] and digest(blob) == row["package"])
    with (destination/(row["task"]+".zip")).open("xb") as f:
        f.write(blob)
    return blob


def software_grade(row, blob, held):
    import grade_e9 as pins
    require(digest((ROOT/"grade_e6.py").read_bytes()) == pins.GRADER)
    import grade_e6 as grader
    worker = ROOT/grader.WORKER
    require(digest(grader.read(worker)) == pins.WORKER)
    metadata = grader.read(held.parent/"grading.json")
    require(digest(metadata) == pins.PINS)
    key = row["task"]
    public = grader.read(pins.PUBLIC/(key+".json"))
    private = grader.read(held/(key+".json"))
    require(digest(public) == pins.PUBLIC_HASHES[key] == row["attachment"])
    require(digest(private) == json.loads(metadata)[key])
    order = json.loads(public)
    require(digest(order["request"].encode()) == row["request_sha256"])
    api = order["interface"]
    extra = json.loads(private)[api["name"]]
    require(len(api["tests"]) == 4 and len(extra) == 12)
    solution = grader.solution(blob)
    results = {}
    for group, tests in (("public", api["tests"]), ("held", extra)):
        fn = dict(name=api["name"], args=api["args"], spec=api["spec"], uses=[], tests=tests)
        # Use precisely the independently pinned E9 worker and isolated subprocess.
        verdict, count = grader.check(worker, True, solution, [fn])
        results[group] = verdict
        results[group+"_checked"] = count
    outcomes = {results["public"], results["held"]}
    results["grade"] = "Fail" if "Fail" in outcomes else ("Pass" if outcomes == {"Pass"} else "Inconclusive")
    return results


def independent(row, blob, held):
    if blob is None:
        return dict(grade="NotRun")
    if row["task"] == ASSET:
        previous = (ROOT/"records/e39"/(ASSET+".zip")).read_bytes()
        require(digest((ROOT/"examples/e38"/(ASSET+".json")).read_bytes()) == row["attachment"])
        return dict(grade="Pass" if blob == previous else "Fail")
    if row["task"] in SOFTWARE:
        return software_grade(row, blob, held)
    import grade_e12
    import grade_e17
    import grade_e18
    name = row["task"]
    grader = {"orchard": grade_e12, "museum": grade_e17, "flora": grade_e18}[name]
    request = grader.ORDERS[name]
    require(digest(request.encode()) == row["request_sha256"] and grader.INPUTS[name] == row["attachment"])
    if name == "orchard":
        ok = grader.product(blob) == grader.EXPECTED[name]
    else:
        source = grader.PUBLIC/(name+(".csv" if name == "museum" else ".zip"))
        try:
            ok = grader.check(name, source, request, blob)
        except ValueError:
            ok = False
    return dict(grade="Pass" if ok else "Fail")


def burst(app, opts, setup):
    lanes = opts.mode == "lanes"
    products = opts.out/"products"
    products.mkdir()
    ready = [prepare(app, key) for key in TASKS]
    costs = dict(preflight=span(setup))
    t = mark()
    ids = [act(app, item, "go")["id"] for item in ready]
    sent_ns = monotonic_ns()-t[0]
    app.pool.submit(lambda: None).result(timeout=600)  # fence over both configured lanes
    costs["production"] = span(t)

    t = mark()
    rows = [observe(app, k, i, lanes) for k, i in zip(TASKS, ids, strict=True)]
    blobs = [retrieve(app, i, r, products) for i, r in zip(ids, rows, strict=True)]
    costs["download"] = span(t)
    # No held test is opened until all workers have finished and every product is sealed.
    t = mark()
    for row, blob in zip(rows, blobs, strict=True):
        row.update(independent(row, blob, opts.held))
    costs["independent"] = span(t)
    t = mark()
    for row, ident in zip(rows, ids, strict=True):
        row["client_accepted"] = False
        if row["grade"] == "Pass":
            item = app.state(*CLIENT, ident)["case"]
            item = act(app, item, "review", outcome="accept", score=5, fit=True, useful=True,
                       note="Synthetic fixture; independent acceptance passed.")
            require(item["status"] == "Accepted")
            row["client_accepted"] = True
    costs["scripted_reviews"] = span(t)
    costs["end_to_end"] = span(setup)

    def stats(group):
        counts = {k: sum(r[k] for r in group) if all(r[k] is not None for r in group) else None
                  for k in COUNTERS}
        return dict(orders=len(group), delivered=sum(r["delivered"] for r in group),
                    good=sum(r["grade"] == "Pass" for r in group),
                    escaped=sum(r["grade"] == "Fail" for r in group),
                    inconclusive=sum(r["grade"] == "Inconclusive" for r in group),
                    queued_out=sum(r["expired_in_queue"] for r in group), **counts)

    total = stats(rows)
    return dict(protocol="lanes/1", mode=opts.mode, cpu_affinity_count=len(os.sched_getaffinity(0)),
                model="q40", inference_slots=1, go_burst_ns=sent_ns, costs=costs, total=total,
                software=stats(rows[:len(SOFTWARE)]), sheets=stats(rows[len(SOFTWARE):-1]),
                asset=stats(rows[-1:]),
                good_per_hour={k: total["good"]*3.6e12/costs[k]["wall_ns"]
                               for k in ("production", "end_to_end")},
                scripted_go=len(ready), scripted_reviews=sum(r["client_accepted"] for r in rows),
                actual_human_interventions=0, rows=rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=("fifo", "lanes"))
    ap.add_argument("out", type=Path)
    ap.add_argument("--held", type=Path, default=ROOT/"private/e9/held")
    opts = ap.parse_args()
    os.umask(0o077)
    cpus = sorted(os.sched_getaffinity(0))[:4]
    require(len(cpus) == 4)
    os.sched_setaffinity(0, cpus)
    require(os.sched_getaffinity(0) == set(cpus))
    require(all(Path(os.environ.get(k, "")).is_file() for k in ("E9_Q40", "E4_SERVER")))
    require(all((opts.held/(k+".json")).is_file() for k in SOFTWARE))
    opts.out = opts.out.absolute()
    opts.out.mkdir(parents=True, exist_ok=False)
    from cpe_front.service import Service
    from cpe_front import qualification as q
    t = mark()
    catalog = opts.out/"site-qa.json"
    attach = ROOT/"examples/e38"
    catalog.write_bytes(q.build([((attach/(ASSET+".json")).read_bytes(),
                                  (attach/"checks"/(ASSET+".json")).read_bytes())]))
    os.environ.update({q.BOOK: str(catalog), q.APPROVAL: digest(catalog.read_bytes())})
    app = Service(opts.out/"site", lanes=opts.mode == "lanes")
    try:
        report = burst(app, opts, t)
    finally:
        app.close()
    with (opts.out/"summary.json").open("x") as f:
        json.dump(report, f, sort_keys=True, indent=2)
        f.write("\n")
    print(json.dumps({"mode": opts.mode, "total": report["total"], "costs": report["costs"]}))


if __name__ == "__main__":
    main()
