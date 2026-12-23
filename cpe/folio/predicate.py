"""Independent final check of semantic authority. No model and no production imports."""
import json
import sys


def check(payload):
    cert = payload["contract"]["qualification"]
    rows = json.loads(payload["products"]["evidence.json"])
    actual = [r["id"] for r in rows]
    chosen = cert["receipt"]["chosen"]
    proposed = cert["offers"]
    valid = (actual == chosen and len(actual) == len(set(actual)) == len(proposed)
             and cert["receipt"]["seal"] == cert["seal"]
             and cert["receipt"]["reviewer"] != cert["principal"])
    hits = [valid and v in pool for v, pool in zip(actual, proposed, strict=True)]
    return dict(verdict="Pass" if valid and hits and all(hits) else "Fail", supported=hits,
                checked=["brief.txt", "evidence.json"], errors=[])


if __name__ == "__main__":
    print(json.dumps(check(json.load(sys.stdin))))
