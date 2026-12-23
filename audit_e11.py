"""Re-evaluate E11 selection and the locked comparison including the failed trials."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from audit_e5 import exposure
from audit_e6 import freeze, public_grade, untimed
from audit_e8 import files, compare_trace
from audit_e9 import rescore
from audit_e10 import replay_run
from cpe.generative import runtime, llama
from cpe.generative.verify import verify
from cpe.plant import Plant, decode, read, require, encode, save_new
import grade_e10
import grade_e11
from line_e11 import SCREEN, FINAL
from recheck_e7 import unpack
from results_e9 import measure_orders, rank

DEST = Path("records/e11")
REVISIONS = {
    "flow": "6a3e10b8005a55f84f5b1172af7f3c02ca17af11",
    "plain": "b2ec5071fd19d782e272668c53349fc0794adf3c",
    "example": "19682b4ea98959dcbc38c92f77d2be1e7f207080",
}
CONFIRM = REVISIONS["example"]


def measure(folder, harness, final):
    exam = grade_e11 if final else grade_e10
    return measure_orders(folder, ("q40", harness), FINAL if final else SCREEN,
                          exam.PUBLIC, exam.PINS, exam.PUBLIC_HASHES, 24)


def select(root):
    groups = {key: measure(root/key, key, False) for key in REVISIONS}
    selected = max(groups, key=lambda key: rank(groups[key]))
    require(rank(groups[selected])[0] and selected != "flow", "no eligible configuration")
    return selected, groups


def results(root):
    selected, groups = select(root)
    groups["baseline"] = measure(root/"baseline", "literal", True)
    groups["candidate"] = measure(root/"candidate", selected, True)
    def goods(key):
        return {k for k, v in groups[key]["runs"].items() if v["accepted"]}
    old, new = goods("baseline"), goods("candidate")
    left, right = (groups[key]["total"] for key in ("baseline", "candidate"))
    threshold = (new > old and right["good_per_hour"] >= left["good_per_hour"] or
                 bool(new) and new == old and right["good_per_hour"] >= 1.15*left["good_per_hour"])
    return dict(selected=selected, groups=groups, gained=sorted(new-old), lost=sorted(old-new),
                numeric_pass=threshold and not right["escapes"] and not right["inconclusive"])


def pack(root):
    data = results(root)
    products = DEST/"products"
    products.mkdir(parents=True)
    save_new(DEST/"results.json", encode(data))
    with ZipFile(DEST/"traces.zip", "x", compression=ZIP_DEFLATED) as archive:
        for key, group in data["groups"].items():
            folder = root/key
            for name in ("installation.json", "time.jsonl", "grade.json"):
                archive.writestr(key+"/"+name, read(folder/name))
            for task, row in group["runs"].items():
                path = folder/"runs"/task
                pins = decode(read(path/"manifest.json"))
                for name in sorted(set(pins) | {"manifest.json"}):
                    archive.writestr(key+"/runs/"+task+"/"+name, read(path/name))
                if row["accepted"]:
                    save_new(products/(key+"-"+task+".zip"), read(path/"delivery.zip"))


def replay(root, held):
    unpack(DEST/"traces.zip", root)
    data = results(root)
    require(encode(data) == read(DEST/"results.json"), "changed measurement")
    refs = set(REVISIONS.values()) | {CONFIRM, grade_e11.BASE, grade_e10.BASE}
    lines = {rev: freeze(root, rev) for rev in refs}
    products = set()
    for key, group in data["groups"].items():
        final = key in {"baseline", "candidate"}
        exam = grade_e11 if final else grade_e10
        folder = root/key
        setup = decode(read(folder/"installation.json"))
        profile = llama.approved(setup["profile"])
        revision = REVISIONS.get(key, CONFIRM)
        require(setup["revision"] == revision, "wrong controller")
        if held:
            rescore(folder, exam, held[int(final)])
        scores = decode(read(folder/"grade.json"))
        store = Plant(root/("original-"+key))
        current = Plant(root/("installed-"+key))
        pins = {}
        for task, row in group["runs"].items():
            path, source = folder/"runs"/task, exam.PUBLIC/(task+".json")
            old, score = files(path), scores[task]
            public_grade(lines[exam.BASE].worker, True, source, old, score, pins)
            stats = decode(old["summary.json"])
            events = list(map(decode, old["events.jsonl"].splitlines()))
            calls, tests = exposure(events, stats, {}, 71, profile=profile)
            require(len(tests) == sum(c["state"] == "ok" for c in calls)+int(score["delivered"]),
                    "test count")
            args = task, source, profile, calls, setup["harness"], row["elapsed_ns"], stats
            line = lines[revision]
            pinned = replay_run(line.runtime, store, *args)
            require(untimed(pinned) == untimed(old), "original execution drift")
            # The rejected first grammar is deliberately absent from the release.
            if key != "flow":
                compare_trace(old, replay_run(runtime, current, *args))
            if score["delivered"]:
                request = decode(read(source))["request"]
                require(line.verify(path, source, request) ==
                        verify(current.lookup(task), source, request), "shipment drift")
            if score["accepted"]:
                name = key+"-"+task+".zip"
                products.add(name)
                require(read(DEST/"products"/name) == old["delivery.zip"], "product drift")
        print("PASS", key, len(group["runs"]), "sealed orders, consumption, control and shipment")
    require(products == {f.name for f in (DEST/"products").iterdir()}, "product inventory")
    print("PASS E11", "including independent rescore" if held else "public replay")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--held", nargs=2, type=Path, metavar=("E10", "E11"))
    args = parser.parse_args()
    if args.pack:
        pack(args.pack)
    with TemporaryDirectory() as tmp:
        replay(Path(tmp), args.held)
