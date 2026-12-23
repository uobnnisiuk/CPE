"""Capture closed synthetic cohorts and re-run frozen controllers without a model."""
import argparse
import importlib
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import grade_e32
from audit_e6 import freeze
from bench_folio import batch
from cpe.plant import audit, decode, digest, encode, read, require, save_new, version

STUDIES = {32: ("0c066b183cdefb48f7e442b9d9259af91728974d", ("reader", "paired", "contrast"))}


def names(root, orders):
    yield "grade.json"
    for key in orders:
        yield key+".json"
        yield key+"/input.json"
        for phase in ["prepare", "job"]:
            base = f"{key}/runs/{phase}/"
            for k in sorted(set(audit(root/base)) | {"manifest.json"}):
                yield base+k


def extract(file, root, orders):
    with ZipFile(file) as z:
        paths = z.namelist()
        require(len(paths) == len(set(paths)) <= 500 and sum(x.file_size for x in z.infolist()) < 20000000,
                "study size")
        for member in z.infolist():
            name = member.filename
            require(name == member.orig_filename and
                    (name == "grade.json" or name.endswith(".json") and name[:-5] in orders
                     or (name.split("/")[0] in orders and re.fullmatch(
                         r"[a-z0-9-]+/(input\.json|runs/(prepare|job)/[a-z0-9]+\.(jsonl?|zip))", name))),
                    "unexpected archive path")
            (root/name).parent.mkdir(parents=True, exist_ok=True)
            save_new(root/name, z.read(member))
        require(sorted(paths) == sorted(names(root, orders)), "archive inventory")


def assess(era, system, arm, root, held):
    control = importlib.import_module(system+".folio.control")
    orders, pin = batch(era)
    grades = decode(read(root/"grade.json"))
    if held:
        require(grades == grade_e32.grade(era, root, held), "independent grade drift")
    require(grades["era"] == era and grades["orders"].keys() == orders.keys(), "grade inventory")
    rows = {}
    bank = None
    for key, raw in orders.items():
        folder = root/key
        meter = decode(read(root/(key+".json")))
        seal, approval = meter["checkpoint"], meter["approval"]
        view = control.panel(folder, raw, seal)
        require(view["ticket"] == key and view["principal"] == "desk" and view["mode"] == arm,
                "assignment drift")
        grade = grades["orders"][key]
        if held:
            catalog = read(held)
            require(digest(catalog) == pin, "held digest")
            flags = grade_e32.attest(view["order"], view["offers"], decode(catalog)[key])
            decide = importlib.import_module(system+".folio.allocation").decide
            require(version(decide(view, "examiner", flags)) == approval, "authority mismatch")
        status = control.verify(folder, raw, seal, approval, inherited=bank)
        job = folder/"runs/job"
        require(meter["manifest"] == grade["manifest"] == digest(read(job/"manifest.json"))
                and grade["status"] == status["status"] and grade["delivery"] == audit(job).get("delivery.zip")
                and (grade["accepted"] + grade["escape"] == (status["status"] == "Delivered"))
                and meter["elapsed_ns"] == sum(meter[k+"_ns"] for k in ("proposed", "review", "release"))
                and status["elapsed_ns"] <= meter["elapsed_ns"]
                and all(meter[k] == status[k] for k in ("status", "calls", "tools", "assessments", "reused",
                                                         "input_tokens", "output_tokens")), "unbound measurement")
        picks = decode(read(job/"review.json"))["chosen"]
        changed = int(bool(picks and any(c != row[0] for c, row in zip(picks, view["offers"], strict=True))))
        rows[key] = dict(**meter, questions=len(view["offers"]), accepted=grade["accepted"],
                         escape=grade["escape"], product=grade["delivery"], alternate=changed)
    totals = {k: sum(row[k] for row in rows.values()) for k in
              ("accepted", "escape", "input_tokens", "output_tokens", "tools", "assessments", "reused",
               "questions", "calls", "elapsed_ns", "review_ns", "replay_ns", "alternate")}
    totals.update(tokens=totals["input_tokens"]+totals["output_tokens"],
                  good_per_hour=round(3.6e12*totals["accepted"]/totals["elapsed_ns"], 3))
    return dict(totals=totals, orders=rows)


def audit_study(era, held=None, source=None):
    ref, arms = STUDIES[era]
    orders, _ = batch(era)
    path = Path(f"records/e{era}")
    if source:
        require(held, "private verification required for publication")
        path.mkdir(exist_ok=True)
        save_new(path/"init.json", read(source/"init.json"))
        for arm in arms:
            base = source/arm
            with ZipFile(path/(arm+".zip"), "x") as z:
                for file in names(base, orders):
                    z.writestr(ZipInfo(file), read(base/file), compress_type=ZIP_DEFLATED)
    report = {}
    with TemporaryDirectory() as tmp:
        system = freeze(Path(tmp), ref).runtime.__name__.split(".")[0]
        for arm in arms:
            dest = Path(tmp)/arm
            extract(path/(arm+".zip"), dest, orders)
            report[arm] = assess(era, system, arm, dest, held)
            print(arm, report[arm]["totals"])
            for key, row in report[arm]["orders"].items():
                if row["status"] == "Delivered":
                    file = path/"products"/(arm+"-"+key+".zip")
                    if source:
                        file.parent.mkdir(exist_ok=True)
                        save_new(file, read(dest/key/"runs/job/delivery.zip"))
                    require(digest(read(file)) == row["product"], "published product")
    if source:
        save_new(path/"results.json", encode(report))
    require(read(path/"results.json") == encode(report), "report drift")
    print("PASS", era, "sealed production, approvals, costs, products", "independent regrade" if held else "")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("era", type=int, choices=STUDIES)
    cli.add_argument("--held", type=Path)
    cli.add_argument("--capture", type=Path)
    args = cli.parse_args()
    audit_study(args.era, args.held, args.capture)
