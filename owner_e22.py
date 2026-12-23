"""Simulation fixture only. Return one signed-off example, never an acceptance test."""
from hashlib import sha256
import json
from pathlib import Path
import sys


def respond(bank, query, answer):
    raw = query.read_bytes()
    q = json.loads(raw)
    index = q["index"]
    if type(index) is not int or not 0 <= index < 32:
        raise ValueError("owner scope")
    row = json.loads(bank.read_bytes())[index]
    if row["args"] != q["args"]:
        raise ValueError("question mismatch")
    with answer.open("x") as stream:
        json.dump(dict(question=sha256(raw).hexdigest(), answer=row), stream)


if __name__ == "__main__":
    respond(*map(Path, sys.argv[1:]))
