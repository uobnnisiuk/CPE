"""Compare the same E11 responses, then check a fresh order separately."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from audit_e5 import accept, exposure
from audit_e6 import freeze, public_grade, untimed
from audit_e8 import compare_trace, files
from audit_e9 import repeat, rescore
from cpe.generative import llama, verify
from cpe.plant import audit, decode, read, require, encode, save_new, version
import grade_e10
from grade_pilot_e10 import subset
from line_e11 import sources
from probe_e13 import replay
from repeat_e13 import different
from recheck_e7 import unpack
from results_e9 import measure_orders

DEST = Path("records/e13")
BASE = Path("records/e11")
LIVE = "9ad49c8f5263cf62e3aa2f68f08e33ae48b6ee07"
TASKS = ("depot",)


def pack(folder):
    DEST.mkdir(parents=True)
    with ZipFile(DEST/"traces.zip", "x", compression=ZIP_DEFLATED) as z:
        for area in ("live", "replay"):
            root = folder/area
            for key in (["grade.json"] if area == "replay" else
                        ["grade.json", "time.jsonl", "installation.json"]):
                z.writestr(area+"/"+key, read(root/key))
            for task in (TASKS if area == "live" else [k for k, _ in sources("screen")]):
                path = root/"runs"/task
                for key in sorted(set(audit(path)) | {"manifest.json"}):
                    z.writestr(area+"/runs/"+task+"/"+key, read(path/key))


def history(path):
    events = list(map(decode, read(path/"events.jsonl").splitlines()))
    stats = decode(read(path/"summary.json"))
    calls, tests = exposure(events, stats, {}, 71, profile=llama.Local("q40").profile)
    edits = [e["details"]["edit"] for e in events if e["event"] == "Generated"]
    require(len(tests) == len(edits)+int(stats["status"] == "Delivered"), "lost test")
    return stats, calls, edits


def check_cli(tmp, held, worker, pins, *, archive=DEST/"regression"/"cli.zip",
              revision="750b5975daddc38a620779cc6c92dbabe8a46a15"):
    """A separate integration check. Exclude it from the selection experiment."""
    root = tmp/"cli"
    unpack(archive, root)
    path = root/"runs"/"depot"
    src = grade_e10.PUBLIC/"depot.json"
    release = freeze(tmp, revision)
    checked = release.verify(path, src, decode(read(src))["request"])
    summary = decode(read(root/"submit.json"))
    startup = summary.pop("startup_ns")
    stats, calls, edits = history(path)
    require(type(startup) == int and startup > 0 and len(calls) == 1
            and edits == ["suite-comment"], "CLI resources or edits")
    require(checked == decode(read(root/"verify.json")) and
            summary == dict(stats, id="depot", delivery="delivery.zip", sha256=checked["package"])
            and read(path/"delivery.zip") == read(DEST/"depot.zip"), "CLI delivery")
    score = decode(read(root/"grade.json"))["depot"]
    accept(files(path), score, False)
    public_grade(worker, True, src, files(path), score, pins)
    require(score["accepted"] and score["private_checked"] == 24, "CLI inspection")
    if held:
        subset(grade_e10, TASKS, root/"runs", held, root/"again.json")
        fresh = decode(read(root/"again.json"))["depot"]
        require(dict(fresh, elapsed_ns=score["elapsed_ns"]) == score, "CLI rescore")
    print("PASS separate CLI regression and product identity")


def check(tmp, held, writing):
    unpack(BASE/"traces.zip", tmp/"prior")
    unpack(DEST/"traces.zip", tmp)
    before, after, live = tmp/"prior/plain", tmp/"replay", tmp/"live"
    previous = decode(read(BASE/"results.json"))["groups"]["plain"]["runs"]
    original = decode(read(before/"grade.json"))
    require(version({k: v["private_hash"] for k, v in original.items()}) == grade_e10.PINS,
            "prior grade pins")
    require(tuple(t for t, _ in different(before, after)) == TASKS, "reorder coverage")
    worker = freeze(tmp, grade_e10.BASE).worker
    # The installed packaging module is also a pinned input. Compare the
    # exact historical ledger only with its own version; exercise both.
    prior_line = freeze(tmp, "f276dad0478d3b47bae52f9d9210621e766bc536")
    replay(before, tmp/"fresh")
    grades = decode(read(after/"grade.json"))
    require(grades.keys() == grade_e10.PUBLIC_HASHES.keys() == original.keys() and
            version({k:v["private_hash"] for k, v in grades.items()}) == grade_e10.PINS, "grading pins")
    if held:
        rescore(after, grade_e10, held)
        subset(grade_e10, TASKS, live/"runs", held, live/"again.json")
        def timeless(path):
            return {k: {n:x for n,x in v.items() if n != "elapsed_ns"}
                    for k,v in decode(read(path)).items()}
        require(timeless(live/"grade.json") == timeless(live/"again.json"), "fresh grades")
    rows = {}
    pins = {}
    for task, src in sources("screen"):
        old = before/"runs"/task
        path = after/"runs"/task
        record = files(path)
        accept(files(old), original[task], False)
        accept(record, grades[task], False)
        public_grade(worker, True, src, record, grades[task], pins)

        prior, inputs, _ = history(old)
        stats, used, edits = history(path)
        require(0 < len(used) <= len(inputs), "unrecorded input")
        original_run = repeat(prior_line.runtime, prior_line.plant, task, src,
                              llama.Local("q40").profile, inputs[:len(used)], "clean")
        require(untimed(original_run) == untimed(record), "historical normalizer drift")
        installed = tmp/"fresh/runs"/task
        compare_trace(record, files(installed))
        require(files(installed)["first.py"] == record["first.py"], "changed first artifact")
        if grades[task]["delivered"]:
            request = decode(read(src))["request"]
            require(prior_line.verify(path, src, request) == verify.verify(installed, src, request),
                    "normalization shipment drift")
        require(previous[task]["accepted"] == original[task]["accepted"], "prior result")
        rows[task] = dict(before=original[task]["accepted"], after=grades[task]["accepted"],
                          first=grades[task]["first"], edits=edits, used=len(used),
                          available=len(inputs), inspection_calls=stats["tools"])
    raw = decode(read(live/"installation.json"))
    require(raw["revision"] == LIVE, "live revision")
    measures = measure_orders(live, ("q40", "clean"), TASKS, grade_e10.PUBLIC,
                             version({k:pins[k] for k in TASKS}), grade_e10.PUBLIC_HASHES, 24)
    line = freeze(tmp, LIVE)
    scores = decode(read(live/"grade.json"))
    require(set(scores) == set(TASKS) == set(measures["runs"]), "live order coverage")
    for key, data in measures["runs"].items():
        path = live/"runs"/key
        src = grade_e10.PUBLIC/(key+".json")
        public_grade(worker, True, src, files(path), scores[key], pins)
        stats, calls, edits = history(path)
        prior = history(before/"runs"/key)[1][0]
        data.update(edits=edits, same_first=prior["response"] == calls[0].get("response") and
                    prior["message"] == calls[0]["message"], previous=previous[key])
        fresh = repeat(line.runtime, line.plant, key, src, raw["profile"], calls, "clean")
        require(untimed(fresh) == untimed(files(path)), "live control")
        if data["accepted"]:
            line.verify(path, src, decode(read(src))["request"])
            if writing:
                save_new(DEST/(key+".zip"), read(path/"delivery.zip"))
            require(read(DEST/(key+".zip")) == read(path/"delivery.zip"), "product")
    eligible = (all(not row["before"] or row["after"] for row in rows.values()) and
                not any(s["inconclusive"] or s["false_accept"] for s in grades.values()) and
                all(r["accepted"] and not r["previous"]["accepted"] and r["same_first"]
                    and r["edits"] == ["suite-comment"] and rows[k]["after"]
                    and r["calls"] <= r["previous"]["calls"] and r["elapsed_ns"] <= r["previous"]["elapsed_ns"]
                    for k, r in measures["runs"].items()))
    data = encode(dict(replay=rows, live=measures, numeric_pass=eligible))
    if writing:
        save_new(DEST/"results.json", data)
    require(read(DEST/"results.json") == data, "summary")
    check_cli(tmp, held, worker, pins)
    print("PASS four recorded inputs and separate real reorder. Eligible:", eligible)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--held", type=Path)
    args = parser.parse_args()
    if args.pack:
        pack(args.pack)
    with TemporaryDirectory() as root:
        check(Path(root), args.held, bool(args.pack))
