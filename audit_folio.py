"""Capture closed synthetic cohorts and re-run frozen controllers without a model."""
import argparse
from collections import Counter
import importlib
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import grade_e32
from audit_e6 import freeze
from bench_folio import batch
from cpe.plant import audit, decode, digest, encode, read, require, save_new, version

STUDIES = {
    32: ("0c066b183cdefb48f7e442b9d9259af91728974d", ("reader", "paired", "contrast")),
    33: ("2fa7b17e7fea6980d1c971889d1ff4fe4908a447", ("fresh", "reuse")),
    35: ("c9535ba64c047d518f8ebe447f54329e73754440", ("contrast", "focus")),
    36: ("b82c78e86d292c2af8fc2b1d61a6e5630a258417", ("contrast", "adaptive")),
}
BURDEN = ("source_chars", "question_chars", "candidate_chars", "review_sessions", "inference_ns")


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


def measurements(meter, status, prep, publication, era):
    counts = {"calls", "tools", "assessments", "reused", "input_tokens", "output_tokens"}
    times = {"proposed_ns", "review_ns", "release_ns", "replay_ns", "elapsed_ns"}
    fields = counts | times | {"checkpoint", "approval", "manifest", "status"}
    if era == 33:
        fields.update({"learning_ns", "publication"})
    require(meter.keys() == fields and meter["status"] == status["status"]
            and all(type(meter[k]) is int and meter[k] == status[k] >= 0 for k in counts),
            "unbound measurement")
    learning = meter.get("learning_ns", 0)
    require(meter.get("publication") == publication and type(learning) is int
            and (learning > 0 if publication else learning == 0), "publication drift")
    # The wall clock includes review and registration. Transcript replay is separate.
    require(all(type(meter[k]) is int and meter[k] > 0 for k in times)
            and meter["elapsed_ns"] == sum(meter[k] for k in ("proposed_ns", "review_ns", "release_ns")) + learning
            and meter["proposed_ns"] >= prep["elapsed_ns"] >= status["inference_ns"]
            and meter["release_ns"] >= status["elapsed_ns"] - prep["elapsed_ns"] >= status["test_ns"],
            "inconsistent times")


def fresh_counts(view, grade, status):
    """Aggregate support counts and review exposure. Characters are not human minutes."""
    order, offers = view["order"], view["offers"]
    sections = order["sections"]
    size = {s["id"]: len(s["origin"])+len(s["text"]) for s in order["sources"]}
    n = len(sections)
    delivered = status["status"] == "Delivered"
    require(not view["fixed"] and status["assessments"] == sum(map(len, offers))
            and type(status["inference_ns"]) is int and status["inference_ns"] > 0
            and all(type(grade[k]) is int and 0 <= grade[k] <= n for k in grade_e32.COUNTS)
            and grade["questions"] == len(offers) == n
            and grade["duplicates"] == n - len({row[0] for row in offers})
            and grade["primary_hits"] <= grade["offer_hits"] <= grade["primary_hits"] + status["assessments"] - n
            and (grade["offer_hits"] == n if delivered else grade["delivered_hits"] == 0)
            and grade["accepted"] == (grade["delivered_hits"] == n), "unbound question counts")
    return dict(**{k: grade[k] for k in grade_e32.COUNTS},
                source_chars=sum(size.values()),
                question_chars=sum(len(s["heading"])+len(s["question"]) for s in sections),
                candidate_chars=sum(size[ref] for row in offers for ref in row),
                review_sessions=1, inference_ns=status["inference_ns"],
                tokens=status["input_tokens"]+status["output_tokens"])


def assess(era, system, arm, root, held):
    control = importlib.import_module(system+".folio.control")
    orders, pin = batch(era)
    grades = decode(read(root/"grade.json"))
    if held:
        require(encode(grades) == encode(grade_e32.grade(era, root, held)), "independent grade drift")
    require(grades.keys() == {"era", "orders", "totals"} and grades["era"] == era
            and grades["orders"].keys() == orders.keys(), "grade inventory")
    rows = {}
    mode = "contrast" if era == 33 else arm
    fresh = era in (35, 36)
    grade_fields = {"status", "accepted", "escape", "manifest", "delivery"}
    if fresh:
        grade_fields.update(grade_e32.COUNTS)
    bank = importlib.import_module(system+".folio.memory").Bank("study") if arm == "reuse" else None
    # Manifest order is the production sequence. Rebuild the owner's generation
    # solely from verified first issues, never from archived cache entries.
    for key, raw in orders.items():
        folder = root/key
        meter = decode(read(root/(key+".json")))
        seal, approval = meter["checkpoint"], meter["approval"]
        view = control.panel(folder, raw, seal)
        require(view["ticket"] == key and view["principal"] == "desk" and view["mode"] == mode,
                "assignment drift")
        grade = grades["orders"][key]
        if held:
            catalog = read(held)
            require(digest(catalog) == pin, "held digest")
            flags = grade_e32.attest(view["order"], view["offers"], decode(catalog)[key], view["fixed"])
            decide = importlib.import_module(system+".folio.allocation").decide
            require(version(decide(view, "examiner", flags)) == approval, "authority mismatch")
        status = control.verify(folder, raw, seal, approval, inherited=bank)
        job = folder/"runs/job"
        delivered = status["status"] == "Delivered"
        require(grade.keys() == grade_fields
                and meter["manifest"] == grade["manifest"] == digest(read(job/"manifest.json"))
                and grade["status"] == status["status"] and grade["delivery"] == audit(job).get("delivery.zip")
                and type(grade["accepted"]) is bool and type(grade["escape"]) is bool
                and grade["accepted"] + grade["escape"] == delivered, "unbound grade")
        receipt = decode(read(job/"review.json"))
        require(receipt["reviewer"] == "examiner" and receipt["decisions"] == status["assessments"]
                and status["reused"] == len(view["fixed"]), "review drift")
        publication = None
        if bank is not None and key.endswith("-first") and delivered:
            publication = bank.add(folder, raw, seal, approval)
        measurements(meter, status, decode(read(folder/"runs/prepare/summary.json")), publication, era)
        picks = receipt["chosen"]
        changed = int(bool(picks and any(c != row[0] for c, row in zip(picks, view["offers"], strict=True))))
        rows[key] = dict(**meter, questions=len(view["offers"]), accepted=grade["accepted"],
                         escape=grade["escape"], product=grade["delivery"], alternate=changed)
        if fresh:
            rows[key].update(fresh_counts(view, grade, status))
    totals = {k: sum(row[k] for row in rows.values()) for k in
              ("accepted", "escape", "input_tokens", "output_tokens", "tools", "assessments", "reused",
               "questions", "calls", "elapsed_ns", "review_ns", "replay_ns", "alternate")}
    totals.update(tokens=totals["input_tokens"]+totals["output_tokens"],
                  good_per_hour=round(3.6e12*totals["accepted"]/totals["elapsed_ns"], 3))
    statuses = Counter(row["status"] for row in rows.values())
    expected = dict(orders=len(rows), delivered=statuses["Delivered"], accepted=totals["accepted"],
                    escapes=totals["escape"], failed=len(rows)-totals["accepted"], statuses=dict(statuses))
    if fresh:
        for field in grade_e32.COUNTS + BURDEN:
            totals[field] = sum(row[field] for row in rows.values())
        expected.update({k: totals[k] for k in grade_e32.COUNTS})
    require(encode(grades["totals"]) == encode(expected), "grade totals")
    if era == 33:
        totals.update(learning_ns=sum(row["learning_ns"] for row in rows.values()),
                      publications=sum(row["publication"] is not None for row in rows.values()),
                      revision_reused=sum(row["reused"] for k, row in rows.items() if k.endswith("-revision")))
    return dict(totals=totals, orders=rows)


def audit_study(era, held=None, source=None):
    ref, arms = STUDIES[era]
    orders, _ = batch(era)
    require(all(re.fullmatch("[a-z][a-z0-9-]{0,63}", k) for k in orders), "order name")
    path = Path(f"records/e{era}")
    init = decode(read((source or path)/"init.json"))
    require(init.keys() == {"init_ns"} and type(init["init_ns"]) is int and init["init_ns"] > 0,
            "initialization measurement")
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
