"""Run a fixed, isolated cohort on a trusted source revision. No grading inputs."""
import argparse
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns

from audit_e6 import freeze
from cpe.plant import decode, digest, encode, read, require, save_new

ORDERS = {24: "survey reservoir tuning cable"}


def run(era, mode, ref, output):
    require(not output.exists(), "new plant required")
    with TemporaryDirectory() as tmp:
        line = freeze(Path(tmp), ref)
        plant = type(line.plant)(output)
        (output/"qa").mkdir()
        local = import_module(line.runtime.__package__ + ".llama").Local
        selection = line.runtime.plugins.Selection(harness=mode)
        start = monotonic_ns()
        with local("q40") as device:
            times = dict(startup_ns=monotonic_ns()-start, ref=ref, mode=mode, orders={})
            for name in ORDERS[era].split():
                src = Path(f"examples/e{era}/{name}.json")
                request = decode(read(src))["request"]
                qa = output/"qa"/src.name
                save_new(qa, encode(dict(contract="examples/1", attachment=digest(read(src)),
                                         policy=decode(read(src.parent/"checks"/src.name)))))
                approval = digest(read(qa))
                begin = monotonic_ns()
                row = line.runtime.submit(plant, name, request, src, device,
                                          selection=selection, route="single",
                                          assurance=qa, expected_assurance=approval)
                times["orders"][name] = monotonic_ns()-begin
                print(name, row["status"], row["reason"], row["calls"], flush=True)
        save_new(output/"times.json", encode(times))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("era", type=int, choices=ORDERS)
    p.add_argument("mode")
    p.add_argument("ref")
    p.add_argument("output", type=Path)
    run(**vars(p.parse_args()))
