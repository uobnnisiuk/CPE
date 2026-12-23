"""Three known regression probes only. Never read future cohorts."""
from pathlib import Path
import argparse

from bench_folio import Local, batch, grade_e32, run_one
from cpe.plant import decode, read, encode, save_new


def preview(path, private, mode):
    path.mkdir(mode=0o700)
    with Local("q40") as model:
        for era, key in [(32, "fellows"), (33, "survey-first"), (32, "walkthrough")]:
            orders, pin = batch(era)
            held = private/f"e{era}"/"exam"/"review.json"
            result = run_one(path/key, key, orders[key], model, mode, held, pin)
            score = grade_e32._one(path/key/"runs/job", orders[key], decode(read(held))[key])
            save_new(path/(key+".json"), encode(dict(**result, grade=score)))
            print(key, result["status"], score["accepted"], result["input_tokens"],
                  result["output_tokens"], result["elapsed_ns"], flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("path", type=Path)
    cli.add_argument("private", type=Path)
    cli.add_argument("mode")
    preview(**vars(cli.parse_args()))
