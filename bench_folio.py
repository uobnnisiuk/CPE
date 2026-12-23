"""Offline study harness. The producer accepts a frozen order, never the held rubric."""
import argparse
from pathlib import Path
import subprocess
import sys
from time import monotonic_ns

from cpe.folio import control
from cpe.folio.allocation import decide
from cpe.generative.llama import Local
from cpe.plant import decode, digest, encode, read, require, save_new, version
import grade_e32


def batch(era):
    base = Path(__file__).resolve().parent/"examples"/f"e{era}"
    manifest = decode(read(base/"manifest.json"))
    cases = {}
    for order in manifest["orders"]:
        key = order["key"]
        raw = read(base/(key+".json"))
        require(key not in cases and digest(raw) == order["sha256"], "study order")
        cases[key] = raw
    return cases, manifest["review"]


def qualify(view, held, pin):
    raw = read(held)
    require(digest(raw) == pin, "study reviewer")
    flags = grade_e32.attest(view["order"], view["offers"], decode(raw)[view["ticket"]], view["fixed"])
    return decide(view, "examiner", flags)


def run_one(root, key, raw, model, mode, held, pin, bank=None):
    start = monotonic_ns()
    view = control.prepare(root, raw, model, principal="desk", ticket=key, mode=mode, inherited=bank)
    prepared = monotonic_ns()
    response = qualify(view, held, pin)
    expected = version(response)
    accepted = monotonic_ns()
    row = control.finish(root, raw, view["seal"], response, expected, inherited=bank)
    end = monotonic_ns()
    require(control.verify(root, raw, view["seal"], expected, inherited=bank) == row, "run verification")
    return dict(checkpoint=view["seal"], approval=expected,
                manifest=digest(read(root/"runs/job/manifest.json")), proposed_ns=prepared-start,
                review_ns=accepted-prepared, release_ns=end-accepted, elapsed_ns=end-start,
                replay_ns=monotonic_ns()-end, **{k: row[k] for k in (
                    "status", "calls", "input_tokens", "output_tokens", "tools", "assessments", "reused")})


def grade(era, out, held):
    subprocess.run([sys.executable, "-I", "-B", Path(__file__).with_name("grade_e32.py"),
                    str(era), out, held, out/"grade.json"], check=True)


def run(out, held):
    orders, pin = batch(32)
    out.mkdir(mode=0o700)
    modes = ("reader", "paired", "contrast")
    for mode in modes:
        (out/mode).mkdir()
    start = monotonic_ns()
    with Local("q40") as model:
        save_new(out/"init.json", encode(dict(init_ns=monotonic_ns()-start)))
        for i, (key, raw) in enumerate(orders.items()):
            for mode in (modes if i%2 == 0 else (modes[1], modes[0], modes[2])):
                row = run_one(out/mode/key, key, raw, model, mode, held, pin)
                save_new(out/mode/(key+".json"), encode(row))
                print(key, mode, row["status"], round(row["elapsed_ns"]/1e9, 3),
                      row["assessments"], flush=True)
    for mode in modes:
        grade(32, out/mode, held)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("out", type=Path)
    cli.add_argument("held", type=Path)
    args = cli.parse_args()
    run(args.out, args.held)
