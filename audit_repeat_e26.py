"""Post-comparison commissioning. Never count the same job as a new evaluation."""
import argparse
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import grade_e26
from audit_e6 import freeze
from audit_e24 import ROOT, qualification
from bench_e24 import APPROVED
from cpe.plant import audit, decode, digest, encode, read, require, save_new
from recheck_e7 import unpack

REVISION = "80bd253984a895c7330261523d255e1120161855"
EDITION = "347fa604f8f3a817a497ced720aedd56886f94afc40a720251acce058e1c0950"
DEST = ROOT/"records/e26"


def regrade(run, held, tmp):
    grader, blob = grade_e26.inspector()
    pins = grade_e26.checked_cases(grader, held)
    worker = tmp/"independent.py"
    save_new(worker, blob)
    return grader.grade(run, "external", held, pins, worker)


def capture(root, held, name="repeat"):
    require(held, "independent grading required")
    run = root/".cpe/runs"/name
    with TemporaryDirectory() as tmp:
        verdict = regrade(run, held, Path(tmp))
    with ZipFile(DEST/(name+".zip"), "x") as out:
        def store(key, data):
            out.writestr(ZipInfo(key), data, compress_type=ZIP_DEFLATED)
        store("grade.json", encode(verdict))
        store("stats.json", read(root/"stats.json"))
        for name in sorted([*audit(run), "manifest.json"]):
            store(run.name+"/"+name, read(run/name))


def check(held):
    with TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        line = freeze(tmp, REVISION)
        admin = import_module(line.runtime.__package__.rsplit(".", 1)[0]+".commission")
        raw, trace = tmp/"prior", tmp/"known"
        unpack(DEST/"compose/traces.zip", raw)
        unpack(DEST/"repeat.zip", trace)
        src = grade_e26.PUBLIC/"clearing.json"
        qa = raw/"qa"/src.name
        qualification(src, qa, grade_e26)
        prior = ROOT/"records/e25/acquisition/edition.json"
        expected = decode(read(DEST/"results.json"))["groups"]["compose"]
        key = admin.propose(raw/"runs/clearing", src, qa, raw/"grade.json",
                            expected["grading"], tmp/"out", prior, APPROVED[-1])
        require(key == EDITION, "unexpected edition")
        for kind in ("proposal", "review", "edition"):
            require(read(tmp/"out"/(kind+".json")) == read(DEST/"acquisition"/(kind+".json")),
                    "acquisition proof")
        for era, pin in enumerate([*APPROVED, EDITION], 24):
            admin.activate(line.plant.root, ROOT/f"records/e{era}/acquisition/edition.json", pin)
        check_shipment(trace, "repeat", line, src, qa, expected, held, tmp)
        from regression_e26 import FINAL
        patched = freeze(tmp, FINAL)
        other = import_module(patched.runtime.__package__.rsplit(".", 1)[0]+".commission")
        for era, pin in enumerate(APPROVED, 24):
            other.activate(patched.plant.root, ROOT/f"records/e{era}/acquisition/edition.json", pin)
        unpack(DEST/"smoke.zip", tmp/"patched")
        check_shipment(tmp/"patched", "smoke", patched, src, qa, expected, held, tmp/"patched")
    print("PASS post-comparison acquisition, activation, known shipment and release smoke")


def check_shipment(trace, name, line, src, qa, expected, held, tmp):
    run = trace/name
    info = line.verify(run, src, decode(read(src))["request"], qa, line.plant.root/"stock.json")
    stats, grade = (decode(read(trace/(k+".json"))) for k in ("stats", "grade"))
    require(stats.pop("startup_ns") > 0 and stats == dict(decode(read(run/"summary.json")),
                id=name, delivery="delivery.zip", sha256=info["package"])
            and stats["calls"] == int(name == "smoke") and stats["tools"] == 2
            and info["package"] == expected["runs"]["clearing"]["delivery"]
            and grade["manifest"] == digest(read(run/"manifest.json"))
            and grade["accepted"] and grade["private_checked"] == 24 and grade["public_checked"] == 5,
            "commissioning result")
    if held:
        actual = regrade(run, held, tmp)
        require(actual == dict(grade, elapsed_ns=actual["elapsed_ns"]), "independent regrade")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--held", type=Path)
    parser.add_argument("--capture", type=Path)
    parser.add_argument("--smoke", type=Path)
    args = parser.parse_args()
    if args.capture:
        capture(args.capture, args.held)
    if args.smoke:
        capture(args.smoke, args.held, "smoke")
    check(args.held)
