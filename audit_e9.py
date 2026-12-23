"""Replay E9 from source-pinned synthetic runs, with optional private regrading."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from audit_e5 import exposure
from audit_e6 import freeze, Transcript, public_grade, untimed
from audit_e8 import files, compare_trace
from cpe.generative import runtime, llama
from cpe.generative.verify import verify
from cpe.plant import Plant, decode, read, require, version, encode, save_new
import grade_e7
import grade_e9
from line_e9 import FINAL, KNOWN, PUBLIC, NEW
from recheck_e7 import unpack
from results_e9 import measure, results, SCREEN


DEST = Path("records/e9")
EARLY = "8d28355848ddc9421827c333cc310a09a81bf3e6"
FIT = "a952668cfbe8423eb7479b2ebdc1f3dabb2912dd"
FOLLOW = "b786f16f3bd00bbec34c4c60fea1172b2276aa41"


class Replay(Transcript):
    def generate(self, message, limit, seed, timeout):
        if self.call["state"] == "fault":
            require(self.call["fault"] == "TimeoutError" and
                    (self.call["maximum"], self.call["seed"]) == (limit, seed), "fault")
            raise TimeoutError
        return super().generate(message, limit, seed, timeout)


def repeat(controller, store, name, source, profile, calls, harness):
    model = Replay(profile, calls)
    choice = controller.plugins.Selection(harness=harness)
    controller.submit(store, name, decode(read(source))["request"], source, model, 71, selection=choice)
    require(next(model.calls, None) is None, "unused responses")
    return files(store.lookup(name))


def rescore(folder, grader, held):
    grader.main(folder/"runs", held, folder/"repeat.json")
    def load(file):
        grades = decode(read(folder/file))
        for g in grades.values():
            g.pop("elapsed_ns")
        return grades
    require(load("grade.json") == load("repeat.json"), "independent score")


def complete(root):
    data = results(root)
    current = measure(root/"recast", ("q40", "recast"))
    old = data["known"]["screen-q40"]
    def good(arm):
        return {k for k, r in arm["runs"].items() if r["accepted"]}

    same = []
    changed = []
    for task in KNOWN:
        def trace(arm):
            path = root/arm/"runs"/task/"events.jsonl"
            return list(map(decode, read(path).splitlines()))

        def first(events):
            d = next(e["details"] for e in events if e["event"] == "Inference")
            return {k:v for k,v in d.items() if k != "elapsed_ns"}

        before, after = trace("screen-q40"), trace("recast")
        if first(before) == first(after):
            same.append(task)
        if any(e["event"] == "Repair" and e["details"]["strategy"] == "recast" for e in after):
            changed.append(task)
    n = current["total"]
    gain = good(current) - good(old)
    lost = good(old) - good(current)
    data["followup"] = dict(result=current, same_first=same, changed=changed,
        gained=sorted(gain), lost=sorted(lost),
        numeric_pass=bool(gain and not lost and not n["escapes"] and not n["inconclusive"] and
                          gain <= set(changed) and same == list(KNOWN) and
                          n["good_per_hour"] >= old["total"]["good_per_hour"]))
    return data


def groups(result):
    return {**result["known"], **result["final"], "recast":result["followup"]["result"]}


def export_product(data, key, task):
    return key in (data["selected"], "candidate") or (
        key == "recast" and task in data["followup"]["gained"])


def pack(root):
    # No discovery or recursive copying of operational materials.
    data = complete(root)
    require(len(data["known"]) == 4 and len(data["final"]) == 2, "group count")
    products = DEST/"products"
    products.mkdir()
    save_new(DEST/"results.json", encode(data))
    with ZipFile(DEST/"traces.zip", "x", compression=ZIP_DEFLATED) as z:
        for key, group in groups(data).items():
            folder = root/key
            for p in ("installation.json","time.jsonl","grade.json"):
                z.writestr(key+"/"+p, read(folder/p))
            for task, row in group["runs"].items():
                path = folder/"runs"/task
                ledger = decode(read(path/"manifest.json"))
                for p in sorted(set(ledger) | {"manifest.json"}):
                    z.writestr(key+"/runs/"+task+"/"+p, read(path/p))
                if row["accepted"] and export_product(data, key, task):
                    save_new(products/(task+".zip"), read(path/"delivery.zip"))


def replay(root, held):
    unpack(DEST/"traces.zip", root)
    data = complete(root)
    require(data == decode(read(DEST/"results.json")), "aggregate mismatch")
    lines = {rev:freeze(root, rev) for rev in (EARLY, FIT, FOLLOW, grade_e9.BASE)}
    control = lines[grade_e9.BASE]
    expected = set()
    for key, group in groups(data).items():
        final = key in data["final"]
        tasks, sources = (FINAL, NEW) if final else (KNOWN, PUBLIC)
        folder = root/key
        setup = decode(read(folder/"installation.json"))
        profile = llama.approved(setup["profile"])
        revision = setup["revision"]
        require(revision == (EARLY if key in SCREEN else FOLLOW if key == "recast" else FIT), "measurement revision")
        line = lines[revision]
        grader = grade_e9 if final else grade_e7
        if held:
            rescore(folder, grader, held[int(final)])
        grades = decode(read(folder/"grade.json"))
        store = Plant(root/("replay-"+key))
        current = Plant(root/("installed-"+key))
        pins = {}
        for task in tasks:
            path, source = folder/"runs"/task, sources/(task+".json")
            old = files(path)
            score = grades[task]
            public_grade(control.worker, True, source, old, score, pins)
            stats = decode(old["summary.json"])
            events = list(map(decode, old["events.jsonl"].splitlines()))
            calls, tests = exposure(events, stats, {}, 71, profile=profile)
            require(all(call["state"] in {"ok","fault"} for call in calls)
                    and len(tests) == sum(c["state"]=="ok" for c in calls)+int(score["delivered"]),
                    "test accounting")
            original = repeat(line.runtime, store, task, source, profile, calls, setup["harness"])
            require(untimed(original) == untimed(old), "pinned order drift")
            installed = repeat(runtime, current, task, source, profile, calls, setup["harness"])
            compare_trace(old, installed)
            if key == "standard":
                prior = repeat(control.runtime, control.plant, task, source, profile, calls, "whole")
                compare_trace(old, prior)
            if score["delivered"]:
                request = decode(read(source))["request"]
                require(line.verify(path, source, request) == verify(current.lookup(task), source, request),
                        "release recheck")
            if export_product(data, key, task) and score["accepted"]:
                product = task+".zip"
                expected.add(product)
                require(read(DEST/"products"/product) == old["delivery.zip"], "product")
        print("PASS",key,len(tasks),"replays, independent grade bindings, costs and release")
    require(expected == {f.name for f in (DEST/"products").iterdir()}, "product set")
    print("PASS E9", "including private rescore" if held else "public replay")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--held", nargs=2, type=Path, metavar=("E7","E9"))
    args = parser.parse_args()
    if args.pack:
        pack(args.pack)
    with TemporaryDirectory() as tmp:
        replay(Path(tmp), args.held)
