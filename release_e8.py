"""Two known orders after stop-path hardening. Separate from independent comparison."""
from pathlib import Path
import subprocess
import sys
import time
from zipfile import ZipFile, ZIP_DEFLATED

from compare_e8 import offline, PUBLIC
from cpe.generative import plugins, rollouts, runtime
from cpe.generative.llama import Local
from cpe.generative.verify import verify
from cpe.plant import Plant, audit, decode, encode, read, require, save_new

CASES = {"sample": PUBLIC/"acorn.json", "guide": Path("examples/e8/moss.json")}


def run(out, archive):
    rev = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
    subprocess.run(["git", "diff", "--exit-code", rev, "--", "cpe", "examples/e8",
                    "release_e8.py"], check=True)
    out.mkdir()
    store = Plant(out)
    sys.addaudithook(offline)
    rollouts.load()
    report = dict(source=rev, outcomes={})
    with Local() as model:
        for mode, source in CASES.items():
            name = "release-"+mode
            start = time.monotonic_ns()
            request = decode(read(source))["request"]
            row = runtime.submit(store, name, request, source, model, 71, route="single",
                                 selection=plugins.Selection(optimizer=mode))
            elapsed = time.monotonic_ns()-start
            path = store.lookup(name)
            audit(path)
            if row["status"] == "Delivered":
                verify(path, source, request)
            if mode == "sample":
                require(row["status"] == "Delivered" and read(path/"delivery.zip") ==
                        read(Path("records/e8/products/integrated-acorn.zip")), "sample product")
            report["outcomes"][name] = dict(elapsed_ns=elapsed, summary=row)
            print(mode, row["status"], row["calls"], round(elapsed/1e9, 2), flush=True)
    save_new(out/"release.json", encode(report))
    with ZipFile(archive, "x", compression=ZIP_DEFLATED) as z:
        z.writestr("release.json", encode(report))
        for name in report["outcomes"]:
            path = store.lookup(name)
            for key in sorted(set(audit(path)) | {"manifest.json"}):
                z.writestr("runs/"+name+"/"+key, read(path/key))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
