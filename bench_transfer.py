"""Compare requalification against a fresh reading on the same six orders."""
import argparse
from pathlib import Path
from time import monotonic_ns

from bench_folio import batch, grade, run_one
from cpe.folio.memory import Bank
from cpe.generative.llama import Local
from cpe.plant import encode, save_new


def run(out, held):
    orders, pin = batch(33)
    out.mkdir(mode=0o700)
    modes = ("fresh", "reuse")
    for arm in modes:
        (out/arm).mkdir()
    bank = Bank("study")
    start = monotonic_ns()
    with Local("q40") as model:
        save_new(out/"init.json", encode(dict(init_ns=monotonic_ns()-start)))
        for i, (key, raw) in enumerate(orders.items()):
            for arm in modes[::1 if i % 2 == 0 else -1]:
                root = out/arm/key
                active = bank if arm == "reuse" else None
                row = run_one(root, key, raw, model, "contrast", held, pin, active)
                row.update(learning_ns=0, publication=None)
                if active and key.endswith("-first") and row["status"] == "Delivered":
                    learn = monotonic_ns()
                    row["publication"] = active.add(root, raw, row["checkpoint"], row["approval"])
                    row["learning_ns"] = monotonic_ns()-learn
                    row["elapsed_ns"] += row["learning_ns"]
                save_new(out/arm/(key+".json"), encode(row))
                print(key, arm, row["status"], round(row["elapsed_ns"]/1e9, 3),
                      row["assessments"], row["reused"], flush=True)
    for arm in modes:
        grade(33, out/arm, held)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("out", type=Path)
    cli.add_argument("held", type=Path)
    args = cli.parse_args()
    run(args.out, args.held)
