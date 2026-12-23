"""Recheck E8 behavior under E9, in addition to audit_e8 in a clean E8 checkout."""
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_e8 import (RECORDS, compare_trace, evaluate, files, generated, pilot_and_search,
                      unpack, usage)
from cpe.generative import plugins, runtime
from cpe.generative.verify import verify
from cpe.plant import Plant, decode, read, require
import release_e8


def main(root):
    unpack(RECORDS/"traces.zip", root)
    pilot_and_search(root)
    evaluate(root, None)
    release = root/"release"
    unpack(RECORDS/"release.zip", release)
    outcomes = decode(read(release/"release.json"))["outcomes"]
    store = Plant(root/"installed")
    for mode, source in release_e8.CASES.items():
        name = "release-"+mode
        old = release/"runs"/name
        summary, calls, _ = usage(old, outcomes[name]["elapsed_ns"])
        require(summary == outcomes[name]["summary"], "old totals")
        fresh = generated(runtime, store, name, source, calls, selection=plugins.Selection(optimizer=mode))
        compare_trace(files(old), fresh)
        if mode == "sample":
            verify(store.lookup(name), source, decode(read(source))["request"])
            require(fresh["delivery.zip"] == read(RECORDS/"products/integrated-acorn.zip"), "product")
        else:
            require({"delivery.zip", "gate.json", "permit.json"}.isdisjoint(fresh), "quarantine")
    print("PASS E8 sample and guide on the installed line")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        main(Path(tmp))
