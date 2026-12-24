"""Fixed cohort contrasts and costs. Run after verification at each matching tag."""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from study_e59_e61 import cohort
from study_freedom import summarize


def exposure(era, mode):
    root = Path("records", era)
    runs = summarize(root)["orders"]
    links = decode(read(root/"measurements.json"))[mode]
    out = {}
    for key, items in runs.items():
        row = items[mode]
        receipt = links[key]
        out[key] = dict(status=row["terminal"], first=row["first"], last=row["current"],
                        delivered=row["delivered"], measurements=receipt["statuses"],
                        programmed=receipt["equipment"], rechecks=receipt["executions"],
                        unmeasured=receipt["unmeasured_programs"], lost_texts=receipt["unsaved_reports"],
                        comparisons=[receipt["computed"], receipt["rendered"]],
                        stages=row["stages"], tokens=row["used"]["tokens"],
                        controls=row["routes"], ceilings=row["capped"])
    return out


def contrast(a, b):
    require(a.keys() == b.keys(), "not paired")
    labels = {(True,True):"both", (False,False):"neither", (False,True):"rescued", (True,False):"lost"}
    return {k:labels[x["delivered"],b[k]["delivered"]] for k,x in a.items()}


def main():
    old = Path("examples/e61")
    seen = Path("examples/e62x")
    fresh = Path("examples/e62")
    require(read(old/"criteria.json") == read(seen/"criteria.json"), "different private criteria")
    require(decode(read(old/"manifest.json"))["orders"] == decode(read(seen/"manifest.json"))["orders"],
            "different inputs")
    seen_hashes = {x["sha256"] for stage in ("e59","e60","e61","e61x")
                   for x in decode(read(Path("examples",stage,"manifest.json")))["orders"]}
    require(not seen_hashes.intersection(x["sha256"] for x in decode(read(fresh/"manifest.json"))["orders"]),
            "reused input")
    phases = ("e59", "e60", "e61x", "e61", "e62x", "e62")
    stats = {stage:cohort(stage) for stage in phases}
    require(len({x["equipment"] for group in stats.values() for x in group.values()}) == 1, "changed model or budget")
    use = Counter()
    for group in stats.values():
        for arm in group.values():
            use.update({k:v for k,v in arm.items() if type(v) is int})
    previous = {k:exposure("e61",k) for k in stats["e61"]}
    known = exposure("e62x","lens")
    unseen = {k:exposure("e62",k) for k in stats["e62"]}
    return dict(total_resource_and_attempt_counts=dict(use), by_round=stats,
                known_contrasts={k:contrast(v,known) for k,v in previous.items()},
                known_lens=known, heldout=unseen, new_contrast=contrast(unseen["field"],unseen["lens"]))


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(main()))
