"""Isolated E22/E23 cohorts. The simulated order owner runs separately before synthesis."""
import argparse
from importlib import import_module
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns

from audit_e6 import freeze
from cpe.plant import decode, encode, read, require, save_new

ORDERS = {22: ("offset", "studio", "triage", "cycle"), 23: ("radio", "invoice", "route", "printshop")}


def run(mode, ref, dest, owner, era=22):
    require(mode in (("active", "diverse") if era == 23 else ("passive", "active", "diverse")), "study arm")
    require(not dest.exists(), "fresh research plant")
    with TemporaryDirectory() as tmp:
        line = freeze(Path(tmp), ref)
        runtime = line.runtime
        plant = type(line.plant)(dest)
        local = import_module(runtime.__package__ + ".llama").Local
        clarify = import_module(runtime.__package__ + ".clarify")
        start = monotonic_ns()
        with local("q40") as model:
            times = dict(mode=mode, ref=ref, startup_ns=monotonic_ns()-start, preparation={}, orders={})
            for name in ORDERS[era]:
                start = monotonic_ns()
                public = Path(f"examples/e{era}")
                args = (plant, name, public/(name+".json"), public/(name+"-pool.json"), mode)
                query = clarify.prepare(*args)
                response = Path(tmp)/(name+".json")
                subprocess.run([sys.executable, "-I", "-B", "owner_e22.py", str(owner/(name+".json")),
                                str(dest/"queries"/(name+".json")), str(response)], check=True,
                               timeout=5, env={})
                bound = clarify.prepare(*args, reply=response)
                src = dest/"orders"/(name+".json")
                request = decode(read(src))["request"]
                choice = runtime.plugins.Selection(harness=bound["route"])
                begin = monotonic_ns()
                times["preparation"][name] = begin-start
                row = runtime.submit(plant, name, request, src, model, route="single", selection=choice,
                                     expected_attachment=bound["target"], spent_ns=begin-start)
                times["orders"][name] = monotonic_ns()-begin
                print(mode, name, query["index"], bound["eliminated"], choice.harness,
                      row["status"], row["reason"], flush=True)
        save_new(dest/"times.json", encode(times))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("passive", "active", "diverse"))
    parser.add_argument("--era", type=int, choices=ORDERS, default=22)
    parser.add_argument("ref")
    parser.add_argument("dest", type=Path)
    parser.add_argument("owner", type=Path)
    run(**vars(parser.parse_args()))
