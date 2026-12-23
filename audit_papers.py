"""Capture synthetic studies or replay their frozen controllers offline. No live inference."""
import argparse
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import grade_papers
from audit_e6 import freeze
from bench_papers import ORDERS, PINS, installed
from cpe.plant import audit, decode, digest, encode, read, require, save_new, version

STUDIES = {
    30: ("be1adf08b04ba84f8a1d6edc56105bbb91e10612", "index reader revised selected"),
    29: ("e563a468d111c1d57e1c05f2c869d2483840448f", "index reader adaptive revised"),
    28: ("76f419ad682fcefb34d56fd357e4b6ab741f6e54", "index reader adaptive"),
    27: ("65cefb9aea4433141c3358edb3e93b964db93cbf", "index reader"),
}


def redact(score):
    score = dict(score)
    score["hits"] = sum(score.pop("supported"))
    return score


def capture(source, target, names):
    scores = decode(read(source/"grade.json"))
    require(scores.keys() == set(names), "grade inventory")
    with ZipFile(target, "x") as archive:
        def put(name, data):
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)

        put("times.json", read(source/"times.json"))
        put("assessment.json", encode({n: redact(scores[n]) for n in names}))
        for n in names:
            path = source/"runs"/n
            for file in sorted(set(audit(path)) | {"manifest.json"}):
                put(f"runs/{n}/{file}", read(path/file))


def restore(target, tmp, names):
    with ZipFile(target) as archive:
        require(len(archive.namelist()) == len(set(archive.namelist())) <= 200, "archive inventory")
        for member in archive.infolist():
            name = member.filename
            parts = name.split("/")
            require(name == member.orig_filename and member.file_size < 2000000
                    and (name in ("times.json", "assessment.json") or
                         (len(parts) == 3 and parts[0] == "runs" and parts[1] in names and
                          parts[2].isascii() and parts[2].replace(".", "").isalnum() and
                          parts[2] not in (".", "..") and "\\" not in parts[2])), "archive member")
            path = tmp/name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(archive.read(member))
    return decode(read(tmp/"times.json")), decode(read(tmp/"assessment.json"))


def recorded(equipment, path, events):
    """Bind only the archived reviewer observation, in a disposable replay namespace."""
    original = equipment.Cell.perform

    def perform(cell, role, op, node, *args, selected=None):
        if op != "properties":
            return original(cell, role, op, node, *args, selected=selected)
        row, = [e["details"] for e in events if e["sender"] == "XRI" and e["event"] == op]
        answer = decode(read(path/"evidence.json"))["properties"]
        require(role == "QA" and node == "qa" and cell.choices(role, op) and
                row["input"] == version(args) and row["output"] == version(answer), "review binding")
        cell.totals["tools"] += 1
        device = cell.bank.allocate(cell.guard, equipment.need(op), role, selected)
        require(row["device"] == device.identity and row["call"] == cell.guard.calls, "review authorization")
        cell.totals["test_ns"] += row["elapsed_ns"]
        cell.log.send("observation", "XRI", role, op, **row)
        return answer

    return patch.object(equipment.Cell, "perform", perform)


def check(path, score, ns, era, mode, package, held):
    name = path.name
    root = Path(f"examples/e{era}")
    src = root/(name+".json")
    order = decode(read(src))
    approval = dict(row.split() for row in (root/"approvals.txt").read_text().splitlines())[name]
    profile = decode(read(path/"objective.json"))["equipment"]
    args = dict(review_file=held, review_key=name, review_pin=PINS[era], expected_review=approval,
                expected_order=digest(read(src)), **installed(era, mode))
    public = grade_papers.grade(path, read(src), [[s["id"] for s in order["sources"]]]*len(order["sections"]),
                                PINS[era], era)
    for key in ("manifest", "order", "status", "delivery", "valid"):
        require(public[key] == score[key], "structure drift")
    events = [decode(x) for x in read(path/"events.jsonl").splitlines()]
    hits = [e["details"]["hits"] for e in events if e["sender"] == "XRI" and e["event"] == "properties"]
    require(hits == ([score["hits"]] if public["valid"] else []) and
            0 <= score["hits"] <= len(order["sections"]) and not score["escape"]
            and score["accepted"] == (public["status"] == "Delivered") ==
            (public["valid"] and score["hits"] == len(order["sections"])), "acceptance drift")
    if public["valid"]:
        lineage = decode(read(path/"g3.json"))["lineage"]
        for k, row in lineage.items():
            action, = [e for e in events if e["sender"] == "XRI" and e["details"]["call"] == row["call"]]
            state, = [e["details"] for e in events if e["event"] == "StageAccepted" and e["details"]["node"] == k]
            require(action["event"] == row["operation"] and state["call"] == row["call"] and
                    all(action["details"][a] == row[a] for a in ("device", "input", "output")), "lineage")
    verify = import_module(package+".assess").verify
    if held:
        verify(path, src, profile, **args)
    else:
        with recorded(import_module(package+".evidence.equipment"), path, events):
            verify(path, src, profile, **args)
    summary = decode(read(path/"summary.json"))
    require(summary["inference_ns"] + summary["test_ns"] < ns <= 100_000_000_000, "duration")
    plan = decode(read(path/"g2.json"))
    row = {k: summary[k] for k in ("calls", "input_tokens", "output_tokens", "tools", "test_ns",
                                    "inference_ns", "reason", "charges", "intervention")}
    return dict(**row, **score, wall_ns=ns, fields=len(order["sections"]), routes=plan["decisions"])


def study(era, held=None, source=None):
    ref, modes = STUDIES[era]
    names = ORDERS[era].split()
    root = Path(f"records/e{era}")
    if source:
        require(held is not None, "capture needs regrading")
        (root/"products").mkdir(parents=True, exist_ok=True)
    result = {}
    for mode in modes.split():
        target = root/(mode+".zip")
        if source:
            capture(source/mode, target, names)
        with TemporaryDirectory() as folder:
            tmp = Path(folder)
            times, scores = restore(target, tmp, names)
            require(times["ref"] == ref and times["mode"] == mode and times["era"] == era and
                    set(names) == scores.keys() == times["orders"].keys(), "unapproved measurement")
            if held:
                grade_papers.main(era, tmp/"runs", held, PINS[era], tmp/"exam")
                for name, full in decode(read(tmp/"exam")).items():
                    expected = redact(full)
                    expected["elapsed_ns"] = scores[name]["elapsed_ns"]
                    require(expected == scores[name], "grade drift")
            line = freeze(tmp, ref)
            package = line.runtime.__package__.rsplit(".", 1)[0]
            rows = {}
            for name in names:
                run = tmp/"runs"/name
                row = check(run, scores[name], times["orders"][name], era, mode, package, held)
                if row["accepted"]:
                    file = root/"products"/(mode+"-"+name+".zip")
                    if source:
                        save_new(file, read(run/"delivery.zip"))
                    require(digest(read(file)) == row["delivery"], "public delivery drift")
                rows[name] = row
            totals = {k: sum(r[k] for r in rows.values()) for k in next(iter(rows.values()))
                      if k not in ("routes", "reason") and type(next(iter(rows.values()))[k]) in (int, bool)}
            totals["good_per_hour"] = round(totals["accepted"]*3.6e12/totals["wall_ns"], 2)
            result[mode] = dict(archive=digest(read(target)), ref=ref, startup_ns=times["startup_ns"],
                                totals=totals, orders=rows)
            print(era, mode, totals)
    require({p.name for p in (root/"products").iterdir()} ==
            {f"{m}-{n}.zip" for m in result for n, r in result[m]["orders"].items() if r["accepted"]},
            "unapproved product")
    if source:
        save_new(root/"results.json", encode(result))
    require(encode(result) == read(root/"results.json"), "measurement drift")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("era", type=int, choices=STUDIES)
    cli.add_argument("--held", type=Path)
    cli.add_argument("--capture", type=Path, dest="source")
    study(**vars(cli.parse_args()))
