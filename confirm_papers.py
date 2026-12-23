"""Requalify a revised controller against historical responses, with live QA, in temporary plants."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_papers import STUDIES, restore
from bench_papers import ORDERS, PINS, installed
from cpe.evidence.runtime import submit
from cpe.generative.witness import Transcript
from cpe.plant import Plant, audit, decode, digest, read, require


def comparison(path):
    files = audit(path)
    summary = decode(read(path/"summary.json"))
    for key in ("inference_ns", "test_ns"):
        summary.pop(key)
    outcome = [summary, files.get("candidate.zip"), files.get("delivery.zip")]
    for key, omit in [("g2", "g1"), ("g3", "g2"), ("instance", "g2")]:
        if key+".json" in files:
            obj = decode(read(path/(key+".json")))
            obj.pop(omit)
            outcome.append(obj)
    if "evidence.json" in files:
        evidence = decode(read(path/"evidence.json"))
        outcome.append([evidence["result"], evidence["properties"]])
    return outcome


def confirm(era, held, *, export=None):
    root = Path(f"records/e{era}")
    refs = decode(read(root/"results.json"))
    src = Path(f"examples/e{era}")
    approved = dict(line.split() for line in (src/"approvals.txt").read_text().splitlines())
    require(digest(read(held)) == PINS[era], "review")
    for mode in STUDIES[era][1].split():
        with TemporaryDirectory() as tmp:
            archive = root/(mode+".zip")
            require(digest(read(archive)) == refs[mode]["archive"], "changed archive")
            restore(archive, Path(tmp), ORDERS[era].split())
            plant = Plant(Path(tmp)/"fresh" if export is None else export/f"e{era}-{mode}")
            for name in ORDERS[era].split():
                past = Path(tmp)/"runs"/name
                profile = decode(read(past/"objective.json"))["equipment"]
                device = Transcript(profile, [decode(s) for s in read(past/"events.jsonl").splitlines()])
                order = src/(name+".json")
                submit(plant, name, order, device, **installed(era, mode), expected_order=digest(read(order)),
                       review_file=held, review_pin=PINS[era], review_key=name, expected_review=approved[name])
                now = plant.lookup(name)
                require(not device.rows and comparison(now) == comparison(past), f"{era} {mode} {name}")
                hashes = decode(read(now/"g1.json"))["inputs"]
                require(hashes["methods.py"] == digest(read(Path("cpe/methods.py"))), "unbound method")
            print("PASS", era, mode, len(approved), "unchanged decisions, plans, lineage, candidates, QA, products and units")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("era", type=int, choices=STUDIES)
    p.add_argument("held", type=Path)
    confirm(**vars(p.parse_args()))
