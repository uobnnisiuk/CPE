"""Custodian-only replay of the quarantined grading step. No model is loaded."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def rescore(folder, held, files):
    with TemporaryDirectory() as tmp:
        runs = Path(tmp)/"runs"
        scores = Path(tmp)/"scores.json"
        for filename in files:
            with ZipFile(folder/filename) as z:
                for key in z.namelist():
                    run, name = key.split("/")
                    if run in {"", ".", ".."} or name in {"", ".", ".."}:
                        raise ValueError("archive name")
                    (runs/run).mkdir(parents=True, exist_ok=True)
                    with (runs/run/name).open("xb") as f:
                        f.write(z.read(key))
        suite = "holdout" if folder.parent.name == "holdout" else "main"
        subprocess.run([sys.executable, "-I", "-B", "grade_e4.py", Path("examples/e4")/suite,
                        held, runs, scores], check=True, stdout=subprocess.PIPE)
        def normalized(path):
            rows = json.loads(path.read_bytes())
            for row in rows.values():
                del row["elapsed_ns"]
            return rows
        if normalized(scores) != normalized(folder/"scores.json"):
            raise ValueError("grading drift")
        print(folder, len(normalized(scores)), "matched")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 -I -B rescore_e4.py HELD")
    root = Path("records/e4")
    private = Path(sys.argv[1])
    for suite in ("main", "discovery/prefix-v1", "discovery/bound-v2",
                  "holdout/prefix-v1", "holdout/bound-v2", "post"):
        rescore(root/suite, private, ["ledgers.zip"])
    rescore(root/"release", private, ["ledger.zip", "failed.zip"])
    rescore(root/"fault", private, ["ledger.zip"])
    print("PASS frozen public and held cases, all fields except grading time")
