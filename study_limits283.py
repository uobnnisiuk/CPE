"""Offline only, with a closed registry. No inputs, expected values or candidate selection."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from studio_evidence import snapshot
from study_movement153 import outcomes
from study_outcome import receipts


def study(exam):
    root = Path("records/e283")
    data = decode(read(root/"results.json"))
    tests = decode(snapshot(exam,data["criteria"])["q1.exam.json"])
    stats = {}
    for mode, rows in data["arms"].items():
        order, book, _ = receipts(root,mode,"q1")
        require([len(tests[a["name"]]) for a in order["api"]]==[24,24], "wrong size")
        task = []
        for draft in book["attempts"]:
            # Never use this secondary assessment to execute an unobservable draft.
            screen = draft["screen"]
            pair = None
            if screen["checked"]==8:
                success = outcomes(order,draft["text"],tests)
                if success is not None:
                    pair = [sum(lo<i<=lo+24 for i in success) for lo in (0,24)]
            task.append(dict(route=draft["plan"]["route"], held=draft["selected"], independent=pair))
        stats[mode] = task
    return stats


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]))))
