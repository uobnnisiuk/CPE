"""Publish/replay E38 synthetic orders. Optional held checks stay outside the archive."""
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import grade_e38 as grader
from cpe.plant import decode, digest, encode, read, require, save_new, version

RECORDS = grader.ROOT/"records/e38"
MANIFEST = "677981fba4467d9de51779b1564f20fbb1675b8958573b850b1caaa570781dc7"
BOOKS = ("18db3581e2fcc5dfb73725127f8671a503e51ac8e7293751dff378ee3a7c3a8e",
         "2947f17e3b89487a57a6152bfbf3f0e65d0f7656b7e8508a9591d2f0f549f0ca")
JOB = {"decision.json", "delivery.zip", "events.jsonl", "evidence.json", "first.py",
       "g1.json", "g2.json", "g3.json", "gate.json", "instance.json", "manifest.json",
       "objective.json", "permit.json", "summary.json"}
BASE = {"input.json", "assurance.json", "route.json"}
STOCK = {"stock.json"} | {"editions/"+k for k in BOOKS}
ARMS = ("fixed", "adaptive")


def orders():
    raw = read(grader.PUBLIC/"manifest.json")
    require(digest(raw) == MANIFEST, "changed E38 cohort")
    return {d["key"]: d for d in decode(raw)["orders"]}


def members(root):
    """Only known synthetic inputs, named stock editions, closed ledgers and meters."""
    cases = orders()
    require(root.is_dir() and not root.is_symlink()
            and {p.name for p in root.iterdir()} == cases.keys() | {k+".json" for k in cases},
            "cohort inventory")
    parts = {}
    for key, case in cases.items():
        room = root/key
        require(all(p.is_dir() and not p.is_symlink() for p in (room, room/"runs"))
                and {p.name for p in (room/"runs").iterdir()} == {"job"}
                and not (room/"STOP").exists(), "run inventory")
        local = {name: read(room/name) for name in BASE}
        require(digest(local["input.json"]) == case["sha256"]
                and local["input.json"] == read(grader.PUBLIC/(key+".json"))
                and digest(local["assurance.json"]) == case["assurance"]
                and local["assurance.json"] == read(grader.PUBLIC/"checks"/(key+".json")), "cohort drift")
        book, chain = room/"stock.json", room/"editions"
        require(not book.is_symlink() and not chain.is_symlink(), "stock link")
        if book.exists():
            require(chain.is_dir() and {p.name for p in chain.iterdir()} == set(BOOKS)
                    and digest(read(book)) == BOOKS[-1]
                    and all(digest(read(chain/pin)) == pin for pin in BOOKS), "stock drift")
            local.update({name: read(room/name) for name in STOCK})
        else:
            require(not chain.exists() or not list(chain.iterdir()), "orphaned editions")
        job = room/"runs/job"
        manifest, files = grader.sealed(job)
        require(files.keys() < JOB, "unexpected job file")
        files["manifest.json"] = read(job/"manifest.json")
        require(digest(files["manifest.json"]) == manifest, "ledger changed")
        local.update({"runs/job/"+k: v for k, v in files.items()})
        parts.update({key+"/"+k: v for k, v in local.items()})
        parts[key+".json"] = read(root/(key+".json"))
    return parts


def extract(blob, root):
    # Never pass archive paths or modes to an automatic extractor.
    paths = BASE | STOCK | {"runs/job/"+k for k in JOB}
    allowed = {k+"/"+p for k in orders() for p in paths} | {k+".json" for k in orders()}
    with ZipFile(BytesIO(blob)) as z:
        require(not z.comment and len(z.namelist()) == len(set(z.namelist()))
                and set(z.namelist()) <= allowed and sum(x.file_size for x in z.infolist()) <= 20_000_000,
                "archive inventory")
        for entry in z.infolist():
            name = entry.filename
            require(entry.orig_filename == name and entry.compress_type == ZIP_DEFLATED
                    and not entry.comment and not entry.extra and 0 < entry.file_size <= 2_000_000,
                    "archive entry")
            (root/name).parent.mkdir(parents=True, exist_ok=True)
            save_new(root/name, z.read(entry))
        require(set(z.namelist()) == members(root).keys(), "omitted or extra archive members")


def measures(meter, stats, files):
    durations = {"elapsed_ns", "plan_ns", "verification_ns", "cpu_ns"}
    require(meter.keys() == durations | {"starts", "manifest", "route", "status"}
            and all(type(meter[k]) is int and meter[k] > 0 for k in durations)
            and type(meter["starts"]) is int and meter["starts"] == int(stats["calls"] > 0)
            and meter["elapsed_ns"] >= meter["verification_ns"] + meter["plan_ns"]
            + stats["inference_ns"] + stats["test_ns"], "meter mismatch")
    events = [decode(b) for b in files["events.jsonl"].splitlines()]
    for event, count, duration in (("Inference", "calls", "inference_ns"), ("Tested", "tools", "test_ns")):
        times = [r["details"]["elapsed_ns"] for r in events if r["event"] == event]
        require(all(type(t) is int and t > 0 for t in times)
                and len(times) == stats[count] and sum(times) == stats[duration], "usage mismatch")
    # Even failed attempts must contribute to the measured cost.
    calls = [r["details"] for r in events if r["event"] == "Inference"]
    charges = []
    for n, call in enumerate(calls, 1):
        require(call["number"] == n and call["seed"] == 70+n
                and call["state"] in ("ok", "fault", "denied"), "inference sequence")
        if call["state"] == "ok":
            reply = call["response"]
            require(reply["input"] == call["count"] and reply["output"] <= call["maximum"], "call scope")
            charges.append((reply["input"], reply["output"]))
        elif call["state"] == "fault":
            charges.append((call.get("count", 0), call.get("maximum", 0)))
    require(all(type(t) is int and t >= 0 for pair in charges for t in pair)
            and stats["input_tokens"] == sum(i for i, _ in charges)
            and stats["output_tokens"] == sum(o for _, o in charges)
            and stats["plan_calls"] == sum(r["node"] == "plan" for r in calls), "token accounting")
    stops = [r["details"] for r in events if r["event"] == "interlock" and r["sender"] == "GOV"]
    require(stops == ([] if stats["status"] == "Delivered" else
                      [dict(reason=stats["reason"], status=stats["status"])]), "missing refusal")
    if stats["reason"] == "QA denied":
        proof = decode(files["evidence.json"])
        inspection, = [r["details"] for r in events if r["event"] == "Tested" and r["to"] == "QA"]
        require(inspection["node"] == "qa" and inspection["result"]["verdict"] in ("Fail", "Inconclusive")
                and inspection["result"] == proof["result"] and inspection["cases"] == proof["checks"],
                "unsubstantiated QA denial")


def replay(root, policy, grades=None):
    """Re-check the public and supplemental tests. Private verdicts are receipt-only here."""
    from cpe.generative import dispatch
    require(policy in ARMS and (grades is None or grades.keys() == orders().keys()), "unbound arm")
    for key, case in orders().items():
        room = root/key
        meter = decode(read(root/(key+".json")))
        manifest, files = grader.sealed(room/"runs/job")
        raw = read(room/"input.json")
        choice = read(room/"route.json")
        route = decode(choice)
        require(meter["manifest"] == manifest and route["contract"] == "dispatch/1"
                and route["order"] == case["sha256"] and route["assurance"] == case["assurance"]
                and route["policy"] == policy and route["route"] == meter["route"]
                and meter["route"] in ("whole", "menu", "compose")
                and (room/"stock.json").exists() == (meter["route"] == "compose"), "dispatch binding")
        result = dispatch.verify(room, raw, case["assurance"], policy)
        stats = decode(files["summary.json"])
        measures(meter, stats, files)
        if "g2.json" in files:
            g2 = decode(files["g2.json"])
            require(g2["route"] == ("single" if meter["route"] == "whole" else "synthesis")
                    and g2["quality_loop"] == "e5" and g2["normalization"] == "bound-v2",
                    "controller mismatch")
        if stats["status"] != "Delivered":
            interlocks = [e["details"] for e in map(decode, files["events.jsonl"].splitlines())
                          if e["event"] == "interlock" and e["sender"] == "GOV"]
            require(interlocks == [dict(status=stats["status"], reason=stats["reason"])],
                    "missing refusal")
        pins = {"order": case["sha256"], "routing": digest(choice), "assurance": case["assurance"],
                "generative/worker.py": grader.WORKER}
        if meter["route"] == "compose":
            pins["stock"] = BOOKS[-1]
        order = decode(raw)
        api = order["interface"]
        spec = api["spec"] + "\nReturn a dictionary with exactly these fields: " + json.dumps(
            api["fields"], ensure_ascii=False)
        function = dict(name=api["name"], args=api["args"], uses=[], spec=spec, tests=api["tests"])
        qa = decode(read(room/"assurance.json"))["policy"]
        checks = version([dict(function, tests=api["tests"]+qa)])
        status, code, product = grader.validate(files, pins, meter, order["request"], function, checks)
        delivered = status == "Delivered"
        require(len(qa) == 12 and len(api["tests"]) == 5 and status == meter["status"]
                and result["status"] == ("Verified" if delivered else status), "inspection mismatch")
        if grades is None:
            continue
        hidden = grades[key]["private"]
        require(hidden in (("Pass", "Fail", "Inconclusive") if delivered else ("NotRun",)),
                "unbound private verdict")
        worker = grader.ROOT/"cpe/generative/worker.py"
        require(digest(read(worker)) == grader.WORKER, "changed offline worker")
        verdicts = {k: grader.check(worker, True, code, [dict(function, tests=rows)])[0]
                    for k, rows in (("public", api["tests"]), ("qa", qa))}
        accepted = hidden == verdicts["public"] == verdicts["qa"] == "Pass"
        expected = dict(status=status, delivered=delivered, accepted=accepted,
                        escape=delivered and not accepted, manifest=manifest, product=product,
                        public_n=5, qa_n=12, private_n=40, private=hidden, route=meter["route"], **verdicts)
        require(encode(grades[key]) == encode(expected), "grade drift")


def pack(root: Path, dest: Path):
    """Validate a clean extraction before publishing. Never serialize a whole plant directory."""
    require(dest.name in {k+".zip" for k in ARMS} and not dest.exists() and not dest.is_symlink(),
            "new arm archive required")
    out = BytesIO()
    with ZipFile(out, "w") as z:
        for name, data in sorted(members(root).items()):
            z.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    with TemporaryDirectory() as tmp:
        extract(out.getvalue(), Path(tmp))
        replay(Path(tmp), dest.stem)
    dest.parent.mkdir(parents=True, exist_ok=True)
    save_new(dest, out.getvalue())


def audit(private=None):
    for arm in ARMS:
        grades = decode(read(RECORDS/(arm+".json")))
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            extract(read(RECORDS/(arm+".zip")), root)
            replay(root, arm, grades)
            if private is not None:
                require(encode(grader.grade(root, private)) == encode(grades), "held check mismatch")
        print(arm, "replayed", len(grades), "held", "regraded" if private else "record only")


if __name__ == "__main__":
    if len(sys.argv) > 2:
        sys.exit("usage: python3 -B audit_dispatch.py [private/e38/exam]")
    audit(Path(sys.argv[1]) if len(sys.argv) == 2 else None)
