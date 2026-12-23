"""Separate capability test. Physically cap only the first code call, never edit a reply."""
import argparse
from pathlib import Path
import time

from cpe.generative.llama import Local
from cpe.generative.runtime import submit
from cpe.generative.verify import verify
from cpe.plant import Plant, decode, encode, read, save_new


class ShortCompletion(Local):
    clipped = False

    def generate(self, message, limit, seed, timeout):
        if message["format"] == "python" and not self.clipped:
            self.clipped = True
            limit = min(2, limit)
        return super().generate(message, limit, seed, timeout)


def probe(out):
    out.mkdir()
    plant = Plant(out/"plant")
    path = Path("examples/e4/main/alpha.json")
    request = decode(read(path))["request"]
    with ShortCompletion() as model:
        control = dict(injection="first Python response capped at 2 tokens", seed=71,
                       equipment=model.profile, startup_ns=model.startup_ns)
        save_new(out/"injection.json", encode(control))
        start = time.monotonic_ns()
        stats = submit(plant, "short-completion", request, path, model, loop="e4")
        report = dict(stats=stats, elapsed_ns=time.monotonic_ns()-start)
    run = plant.lookup("short-completion")
    if stats["status"] == "Delivered":
        report["replay"] = verify(run, path, request)
    save_new(out/"report.json", encode(report))
    print(stats["status"], stats["calls"], stats["repairs"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    probe(parser.parse_args().directory)
