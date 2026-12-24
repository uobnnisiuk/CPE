"""Replay the three E36 development probes. Separate from both blind cohorts.

Capture alone uses the original private E32/33 rubrics. Public replay verifies
the recorded approval and reruns structural QA, without grading meaning anew.
"""
import argparse
from collections import Counter
import importlib
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

from audit_e6 import freeze
from audit_folio import measurements
from bench_folio import batch
from cpe.plant import audit, decode, digest, encode, read, require, save_new, version
import grade_e32


FROZEN = "b82c78e86d292c2af8fc2b1d61a6e5630a258417"
PILOT = Path(__file__).resolve().parent/"records/e36/pilot.zip"
ARCHIVE = "a7a8769170706e0948fe869cf5486e04a8d0097de70e90004be3a2bf0112be30"
CASES = {"fellows": 32, "survey-first": 33, "walkthrough": 32}
BASE = {"events.jsonl", "manifest.json", "summary.json", "decision.json", "instance.json",
        "objective.json", "g1.json", "g2.json"}
RELEASE = {"g3.json", "candidate.zip", "evidence.json", "gate.json", "permit.json", "delivery.zip"}


def inventory(key, delivered):
    yield key+".json"
    yield key+"/input.json"
    for phase, extra in (("prepare", {"g3.json"}), ("job", {"review.json"} | (RELEASE if delivered else set()))):
        for name in sorted(BASE | extra):
            yield f"{key}/runs/{phase}/{name}"


def pack(source):
    require({p.name for p in source.iterdir()} == set(CASES) | {k+".json" for k in CASES}, "pilot inventory")
    stream = BytesIO()
    with ZipFile(stream, "w") as z:
        for key in CASES:
            runs = source/key/"runs"
            require(not (source/key).is_symlink() and not runs.is_symlink()
                    and {p.name for p in runs.iterdir()} == {"prepare", "job"}, "pilot phases")
            for phase in ("prepare", "job"):
                require(not (runs/phase).is_symlink(), "pilot symlink")
                audit(runs/phase)
            for name in inventory(key, (runs/"job/delivery.zip").exists()):
                z.writestr(ZipInfo(name), read(source/name))
    return stream.getvalue()


def unpack(blob, root):
    with ZipFile(BytesIO(blob)) as z:
        names = z.namelist()
        allowed = [name for k in CASES for name in inventory(k, k+"/runs/job/delivery.zip" in names)]
        require(names == allowed and not z.comment and sum(i.file_size for i in z.infolist()) < 2_000_000,
                "pilot archive inventory")
        for entry in z.infolist():
            require(entry.filename == entry.orig_filename, "pilot archive path")
            file = root/entry.filename
            file.parent.mkdir(parents=True, exist_ok=True)
            save_new(file, z.read(entry))


def inspect(control, root, key, private):
    era = CASES[key]
    orders, pin = batch(era)
    raw, folder = orders[key], root/key
    prep, job = folder/"runs/prepare", folder/"runs/job"
    meter = decode(read(root/(key+".json")))
    grade = meter.pop("grade")
    seal, approval = meter["checkpoint"], meter["approval"]
    view = control.panel(folder, raw, seal)
    require(view["ticket"] == key and view["mode"] == "adaptive" and view["principal"] == "desk"
            and not view["fixed"], "wrong development order")
    status = control.verify(folder, raw, seal, approval)
    measurements(meter, status, decode(read(prep/"summary.json")), None, 36)
    receipt = decode(read(job/"review.json"))
    require(receipt["reviewer"] == "examiner" and version(receipt) == approval
            and grade.keys() == {"manifest", "delivery", "accepted", "escape", "status"}
            and digest(read(job/"manifest.json")) == grade["manifest"] == meter["manifest"]
            and grade["delivery"] == audit(job).get("delivery.zip") and grade["status"] == status["status"]
            and type(grade["accepted"]) is bool and type(grade["escape"]) is bool
            and grade["accepted"] + grade["escape"] == (status["status"] == "Delivered"), "wrong pilot grade")
    if private:
        rubric = read(private/f"e{era}/exam/review.json")
        require(digest(rubric) == pin, "rubric revision")
        allowed = decode(rubric)[key]
        require(encode(grade) == encode(grade_e32._one(job, raw, allowed))
                and grade_e32._assignment(view["offers"], allowed) == receipt["chosen"], "pilot regrade")
    trace = [decode(line) for line in read(prep/"events.jsonl").splitlines()]
    first, = [e["details"]["choices"] for e in trace
              if e["event"] == "Proposed" and e["details"]["node"] == "contrast"]
    branch = decode(read(prep/"g3.json"))["reconsider"]
    changed = [f"q{i}" for i, row in enumerate(view["offers"], 1) if row != first[f"q{i}"]]
    require(changed == branch["changed"] and set(changed) <= set(branch["targets"]), "pilot changes")
    costs = {k: meter[k] for k in ("calls", "input_tokens", "output_tokens", "assessments", "tools",
                                    "elapsed_ns", "review_ns", "replay_ns")}
    costs.update(inference_ns=status["inference_ns"], tokens=meter["input_tokens"]+meter["output_tokens"],
                 targets=len(branch["targets"]), changed=len(changed), accepted=int(grade["accepted"]),
                 escapes=int(grade["escape"]))
    print(key, status["status"], branch["status"], costs)
    return costs


def main(private=None):
    blob = pack(private/"e36/pilot") if private else read(PILOT)
    require(digest(blob) == ARCHIVE, "development record changed")
    total = Counter()
    with TemporaryDirectory() as tmp:
        root = Path(tmp)/"pilot"
        unpack(blob, root)
        system = freeze(Path(tmp), FROZEN).runtime.__name__.split(".")[0]
        control = importlib.import_module(system+".folio.control")
        for key in CASES:
            total.update(inspect(control, root, key, private))
    if private:
        save_new(PILOT, blob)
    print("PASS E36 development", "private regrade" if private else "public replay", dict(total))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--capture", type=Path, metavar="PRIVATE_ROOT")
    main(cli.parse_args().capture)
