"""Closed, paired trials. The private assessor runs after each proposal has been sealed."""
import argparse
from pathlib import Path
from time import monotonic_ns

from bench_folio import batch, grade, run_one
from cpe.generative.llama import Local
from cpe.plant import encode, save_new

ARMS = {35: ("contrast", "focus"), 36: ("contrast", "adaptive")}


def run(era, out, held):
    orders, pin = batch(era)
    out.mkdir(mode=0o700)
    arms = ARMS[era]
    for arm in arms:
        (out/arm).mkdir()
    start = monotonic_ns()
    with Local("q40") as model:
        save_new(out/"init.json", encode(dict(init_ns=monotonic_ns()-start)))
        for i, (ticket, raw) in enumerate(orders.items()):
            for arm in arms[::1 if i % 2 == 0 else -1]:
                row = run_one(out/arm/ticket, ticket, raw, model, arm, held, pin)
                save_new(out/arm/(ticket+".json"), encode(row))
                print(ticket, arm, row["status"], row["assessments"], row["calls"],
                      row["input_tokens"]+row["output_tokens"], round(row["elapsed_ns"]/1e9, 3), flush=True)
    for arm in arms:
        grade(era, out/arm, held)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("era", type=int, choices=ARMS)
    cli.add_argument("out", type=Path)
    cli.add_argument("held", type=Path)
    run(**vars(cli.parse_args()))
