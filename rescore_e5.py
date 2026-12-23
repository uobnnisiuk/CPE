"""Run python3 -I -B rescore_e5.py E4_HELD E5_HELD from the project root.

On success, print PASS followed by the number of archives and total runs.
"""
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


ARCHIVES = ("direct", "known/e4", "known/e5", "final/e4", "final/e5", "release")


def restore(archive, runs):
    runs.mkdir()
    with ZipFile(archive) as ledger:
        for entry in ledger.infolist():
            run, name = entry.orig_filename.split("/")
            if (entry.orig_filename != entry.filename or
                    any(part in {"", ".", ".."} or "\\" in part or ":" in part
                        for part in (run, name)) or
                    stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG)):
                raise ValueError("invalid ledger entry")
            (runs / run).mkdir(exist_ok=True)
            with ledger.open(entry) as src, (runs / run / name).open("xb") as dst:
                shutil.copyfileobj(src, dst)


def normalized(path):
    rows = json.loads(path.read_bytes())
    for row in rows.values():
        del row["elapsed_ns"]
    # Canonical JSON keeps booleans distinguishable from integer counts.
    return {key: json.dumps(row, sort_keys=True, allow_nan=False) for key, row in rows.items()}


def rescore(name, held):
    folder = Path("records/e5") / name
    suite = "known" if name == "release" else name.split("/")[0]
    with TemporaryDirectory() as tmp:
        runs = Path(tmp) / "runs"
        scores = Path(tmp) / "scores.json"
        restore(folder / "ledgers.zip", runs)
        subprocess.run([sys.executable, "-I", "-B", "grade_e5.py", suite, runs, held, scores],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        result = normalized(scores)
        if not result or result != normalized(folder / "scores.json"):
            raise ValueError("grading drift")
        return len(result)


def main(e4_held, e5_held):
    total = sum(rescore(name, e5_held if name.startswith("final/") else e4_held)
                for name in ARCHIVES)
    print("PASS", len(ARCHIVES), total)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except Exception:
        sys.exit("FAIL")
