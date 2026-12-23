"""QA-only authority. The generator sees neither rubric nor corrections."""
from hashlib import sha256
import json
from pathlib import Path
import sys


def review(data, raw, pin, name):
    if sha256(raw).hexdigest() != pin:
        raise ValueError("invalid review commitment")
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("duplicate review key")
        return obj
    valid = json.loads(raw, object_pairs_hook=unique)[name]
    items = json.loads(data["products"]["evidence.json"])
    ids = {src["id"] for src in data["files"]["sources"]}
    if not (type(valid) is list and len(valid) == len(items) == len(data["files"]["sections"])
            and all(type(choices) is list and choices and len(set(choices)) == len(choices)
                    and set(choices) <= ids for choices in valid)):
        raise ValueError("incomplete acceptance")
    checks = [row["id"] in choices for row, choices in zip(items, valid, strict=True)]
    return dict(verdict="Pass" if all(checks) else "Fail", checked=["brief.txt", "evidence.json"],
                errors=[], supported=checks)


if __name__ == "__main__":
    _, path, pin, name = sys.argv
    src = Path(path)
    if src.is_symlink() or not src.is_file() or src.stat().st_size > 200000:
        raise ValueError("invalid review")
    print(json.dumps(review(json.load(sys.stdin), src.read_bytes(), pin, name)))
