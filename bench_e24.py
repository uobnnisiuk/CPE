"""Run a fixed, isolated cohort on a trusted source revision. No grading inputs."""
import argparse
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns

from audit_e6 import freeze
from cpe.plant import decode, digest, encode, read, require, save_new

ORDERS = {24: "survey reservoir tuning cable", 25: "kiln credits contour batches runoff",
          26: "frost backlog ballots descent clearing"}
APPROVED = ["18db3581e2fcc5dfb73725127f8671a503e51ac8e7293751dff378ee3a7c3a8e",
            "2947f17e3b89487a57a6152bfbf3f0e65d0f7656b7e8508a9591d2f0f549f0ca"]
INSTALLATIONS = {(25, "reuse"): 1, (26, "first"): 1, (26, "second"): 2, (26, "compose"): 2}


def harness(mode):
    return "reuse" if mode in ("first", "second") else mode


def install(line, plant, era, mode):
    count = INSTALLATIONS.get((era, mode), 0)
    if not count:
        return {}
    module = import_module(line.runtime.__package__.rsplit(".", 1)[0]+".stock")
    for i in range(count):
        path = Path(f"records/e{24+i}/acquisition/edition.json")
        module.install(plant, path, APPROVED[i])
    return {"expected_stock": APPROVED[count-1]}


def run(era, mode, ref, output):
    require(not output.exists(), "new plant required")
    with TemporaryDirectory() as tmp:
        line = freeze(Path(tmp), ref)
        plant = type(line.plant)(output)
        (output/"qa").mkdir()
        local = import_module(line.runtime.__package__ + ".llama").Local
        start = monotonic_ns()
        options = install(line, plant, era, mode)
        setup = monotonic_ns()-start
        selection = line.runtime.plugins.Selection(harness=harness(mode))
        start = monotonic_ns()
        with local("q40") as device:
            times = dict(startup_ns=monotonic_ns()-start, ref=ref, mode=mode, orders={})
            if options:
                times.update(stock=options["expected_stock"], install_ns=setup)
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
                                          assurance=qa, expected_assurance=approval, **options)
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
