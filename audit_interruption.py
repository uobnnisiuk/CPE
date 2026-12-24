"""Account for sealed work preceding the E36 interruption, outside the complete trial.

With the private study present, replay the original six ledgers and regrade.
Public-only mode checks the published aggregates, not the underlying ledgers.
"""
import argparse
import importlib
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from audit_e6 import freeze
from audit_folio import fresh_counts, measurements
from bench_folio import batch
from cpe.plant import audit, decode, digest, encode, read, require, save_new, version
import grade_e32

ROOT = Path(__file__).resolve().parent
REPORT = ROOT/"records/e36/interruption.json"
FROZEN = "b82c78e86d292c2af8fc2b1d61a6e5630a258417"
ARMS = ("contrast", "adaptive")
KEYS = ("training", "bread", "lexicon")
MISSING = ("adaptive", "lexicon")


def totals(rows):
    require(rows.keys() == set(KEYS), "incomplete interruption inventory")
    fields = ("calls", "input_tokens", "output_tokens", "tokens", "assessments", "tools", "core_ns",
              "inference_ns", "test_ns", "accepted", "escape", "changed", "targets") + grade_e32.COUNTS
    sums = {k: sum(r[k] for r in rows.values()) for k in fields}
    known = [r["elapsed_ns"] for r in rows.values() if r["elapsed_ns"] is not None]
    return dict(**sums, orders=len(rows), timed_orders=len(known), observed_elapsed_ns=sum(known),
                elapsed_ns=sum(known) if len(known) == len(rows) else None)


def inspect(control, work, source, arm, key, raw, allowed):
    # Preserve the interrupted installation. Replay only copied, sealed files.
    original, folder = source/key, work/key
    require(read(original/"input.json") == raw and
            {d.name for d in (original/"runs").iterdir()} == {"prepare", "job"}, "order drift")
    for phase in ("prepare", "job"):
        path = original/"runs"/phase
        dest = folder/"runs"/phase
        dest.mkdir(parents=True)
        for name in audit(path).keys() | {"manifest.json"}:
            save_new(dest/name, read(path/name))
        require(audit(dest) == audit(path), "ledger drift")
    save_new(folder/"input.json", raw)
    prep, job = folder/"runs/prepare", folder/"runs/job"
    seal = digest(read(prep/"manifest.json"))
    approval = digest(read(job/"review.json"))
    manifest = digest(read(job/"manifest.json"))
    view = control.panel(folder, raw, seal)
    require(view["ticket"] == key and view["mode"] == arm and view["principal"] == "desk", "assignment drift")
    status = control.verify(folder, raw, seal, approval)
    binding = dict(checkpoint=seal, approval=approval, manifest=manifest, status=status["status"])
    # _fresh invokes _one, verifies assignment separately, and counts blocked proposals too.
    grade = grade_e32._fresh(work, key, raw, allowed, binding)
    counts = fresh_counts(view, grade, status)
    meter = {}
    if (arm, key) != MISSING:
        meter = decode(read(source/(key+".json")))
        require(all(meter[k] == v for k, v in binding.items()), "unbound outer meter")
        measurements(meter, status, decode(read(prep/"summary.json")), None, 36)
    branch = decode(read(prep/"g3.json")).get("reconsider")
    require((branch is not None) == (arm == "adaptive"), "route mismatch")
    return dict(**binding, **counts, accepted=grade["accepted"], escape=grade["escape"],
                offers=version(view["offers"]), product=grade["delivery"], attachment=digest(raw),
                targets=len(branch["targets"]) if branch else 0, changed=len(branch["changed"]) if branch else 0,
                core_ns=status["elapsed_ns"], elapsed_ns=meter.get("elapsed_ns"), replay_ns=meter.get("replay_ns"),
                **{k: status[k] for k in ("calls", "tools", "assessments", "input_tokens", "output_tokens", "test_ns")})


def rebuild(private):
    source = private/"e36/main"
    require({p.name for p in source.iterdir()} == set(ARMS) | {"init.json"}, "interruption inventory")
    init = decode(read(source/"init.json"))["init_ns"]
    require(type(init) is int and init > 0, "initialization")
    frozen = subprocess.check_output(["git", "show", FROZEN+":examples/e36/manifest.json"], cwd=ROOT)
    require(frozen == read(ROOT/"examples/e36/manifest.json"), "changed study contract")
    orders, pin = batch(36)
    rubric = read(private/"e36/exam/review.json")
    require(digest(rubric) == pin and tuple(orders)[:len(KEYS)] == KEYS, "study drift")
    allowed = decode(rubric)
    arms = {}
    with TemporaryDirectory() as temp:
        root = Path(temp)
        system = freeze(root, FROZEN).runtime.__name__.split(".")[0]
        control = importlib.import_module(system+".folio.control")
        for arm in ARMS:
            names = set(KEYS) | {k+".json" for k in KEYS if (arm, k) != MISSING}
            require({p.name for p in (source/arm).iterdir()} == names, "interruption point")
            rows = {k: inspect(control, root/arm, source/arm, arm, k, orders[k], allowed[k]) for k in KEYS}
            arms[arm] = dict(orders=rows, totals=totals(rows))
    return dict(controller=FROZEN, study=digest(frozen), interrupted=True, init_ns=init, arms=arms)


def main(private, capture):
    if private is None and (ROOT/"private/e36/main").exists():
        private = ROOT/"private"
    if private is not None:
        checked = encode(rebuild(private))
        if capture:
            save_new(REPORT, checked)
        require(read(REPORT) == checked, "interruption report changed")
    else:
        require(not capture, "private study required")
    report = decode(read(REPORT))
    require(report["interrupted"] is True and report["controller"] == FROZEN
            and report["study"] == digest(read(ROOT/"examples/e36/manifest.json"))
            and report["arms"].keys() == set(ARMS), "wrong report")
    for arm, data in report["arms"].items():
        for key, row in data["orders"].items():
            for field in ("elapsed_ns", "replay_ns"):
                require((row[field] is None) == ((arm, key) == MISSING), "missing clock")
        require(encode(data["totals"]) == encode(totals(data["orders"])), "interruption totals")
        print(arm, data["totals"])
    print("PASS E36 interrupted", "private replay and regrade" if private else "public arithmetic only")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--private", type=Path)
    cli.add_argument("--capture", action="store_true")
    main(**vars(cli.parse_args()))
