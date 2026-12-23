"""Check the public E10 production records. Grading material stays outside the archive."""
import argparse
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from audit_e5 import exposure
from audit_e6 import freeze, public_grade, untimed
from audit_e8 import files, compare_trace
from audit_e9 import Replay, repeat, rescore
from cpe.generative import runtime, llama
from cpe.generative.verify import verify
from cpe.plant import Plant, decode, read, require, encode, save_new
import grade_e10
import grade_pilot_e10
from line_e10 import sources
from recheck_e7 import unpack
from results_e10 import results

DEST = Path("records/e10")
PILOT = "5a42d3815814c373a6bcbf6eff60b11c5ea02e98"
CONFIRM = "59e73a02149a9bab11cb5d738963a6dd304c16cb"


def replay_run(controller, store, task, source, profile, calls, harness, duration, stats):
    if stats["reason"] != "deadline":
        return repeat(controller, store, task, source, profile, calls, harness)
    # Transport time is absent on replay. Reproduce only a witnessed terminal
    # timeout that reached the order deadline, never skip a remaining response.
    limit = controller.LIMITS["seconds"]
    require(stats["status"] == "Blocked" and duration >= limit*10**9 and
            stats["inference_ns"] + stats["test_ns"] >= (limit-1)*10**9 and
            calls[-1].get("fault") == "TimeoutError", "unsupported clock boundary")

    class Clocked(Replay):
        expired = False

        def generate(self, *args):
            try:
                return super().generate(*args)
            finally:
                self.expired = self.call is calls[-1]

    model = Clocked(profile, calls)
    clock = SimpleNamespace(monotonic=lambda: time.monotonic() + (limit if model.expired else 0))
    choice = controller.plugins.Selection(harness=harness)
    with patch.object(sys.modules[controller.Guard.__module__], "time", clock):
        controller.submit(store, task, decode(read(source))["request"], source, model, 71, selection=choice)
    require(model.expired and next(model.calls, None) is None, "incomplete time replay")
    return files(store.lookup(task))


def pack(root):
    metrics = results(root)
    products = DEST/"products"
    products.mkdir()
    save_new(DEST/"results.json", encode(metrics))
    with ZipFile(DEST/"traces.zip", "x", compression=ZIP_DEFLATED) as z:
        for key, group in metrics["groups"].items():
            folder = root/key
            for name in ("installation.json", "time.jsonl", "grade.json"):
                z.writestr(key+"/"+name, read(folder/name))
            for task, row in group["runs"].items():
                path = folder/"runs"/task
                ledger = decode(read(path/"manifest.json"))
                for name in sorted(set(ledger) | {"manifest.json"}):
                    z.writestr(key+"/runs/"+task+"/"+name, read(path/name))
                if row["accepted"]:
                    save_new(products/(key+"-"+task+".zip"), read(path/"delivery.zip"))


def replay(root, held):
    unpack(DEST/"traces.zip", root)
    metrics = results(root)
    require(metrics == decode(read(DEST/"results.json")), "changed results")
    lines = {rev: freeze(root, rev) for rev in (PILOT, CONFIRM, grade_e10.BASE)}
    original = lines[grade_e10.BASE]
    products = set()
    pins = {}
    for key, group in metrics["groups"].items():
        final = key.startswith("main-")
        tasks = sources("final" if final else "known")
        folder = root/key
        setup = decode(read(folder/"installation.json"))
        profile = llama.approved(setup["profile"])
        revision = CONFIRM if final else PILOT
        require(setup["revision"] == revision, "wrong controller")
        line = lines[revision]
        if held:
            rescore(folder, grade_e10 if final else grade_pilot_e10, held[int(final)])
        grades = decode(read(folder/"grade.json"))
        store = Plant(root/("original-"+key))
        current = Plant(root/("installed-"+key))
        for task, source in tasks:
            path = folder/"runs"/task
            old, score = files(path), grades[task]
            public_grade(original.worker, True, source, old, score, pins)
            stats = decode(old["summary.json"])
            events = list(map(decode, old["events.jsonl"].splitlines()))
            calls, tests = exposure(events, stats, {}, 71, profile=profile)
            require(all(c["state"] in ("ok", "fault") for c in calls)
                    and len(tests) == sum(c["state"] == "ok" for c in calls)+int(score["delivered"]),
                    "test accounting")
            args = (task, source, profile, calls, setup["harness"],
                    group["runs"][task]["elapsed_ns"], stats)
            pinned = replay_run(line.runtime, store, *args)
            require(untimed(pinned) == untimed(old), "production replay mismatch")
            fresh = replay_run(runtime, current, *args)
            compare_trace(old, fresh)
            if key == "main-whole":
                compare_trace(old, replay_run(original.runtime, original.plant, *args))
            if score["delivered"]:
                request = decode(read(source))["request"]
                require(line.verify(path, source, request) == verify(current.lookup(task), source, request),
                        "release replay")
            if score["accepted"]:
                name = key+"-"+task+".zip"
                products.add(name)
                require(read(DEST/"products"/name) == old["delivery.zip"], "product")
        print("PASS", key, len(tasks), "records, public grades, usage, control, products")
    require(products == {f.name for f in (DEST/"products").iterdir()}, "product set")
    print("PASS E10", "including independent rescore" if held else "public replay")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--held", nargs=2, type=Path, metavar=("E9", "E10"))
    args = parser.parse_args()
    if args.pack:
        pack(args.pack)
    with TemporaryDirectory() as tmp:
        replay(Path(tmp), args.held)
