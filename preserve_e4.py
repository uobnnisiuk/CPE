"""Retain exact sealed trial bytes without checking executable candidates into Python paths."""
import argparse
from pathlib import Path
import shutil
import zipfile

from audit_e4 import audit, ledgers


def pack(source, out):
    before = audit(source)
    out.mkdir(parents=True)
    for name in ("settings.json", "timing.jsonl", "scores.json"):
        shutil.copyfile(source/name, out/name)
    with zipfile.ZipFile(out/"ledgers.zip", "x") as z:
        for run, files in sorted(ledgers(source).items()):
            for key, data in sorted(files.items()):
                z.writestr(zipfile.ZipInfo(run+"/"+key), data, compress_type=zipfile.ZIP_DEFLATED)
                if key == "delivery.zip":
                    target = out/"products"
                    target.mkdir(exist_ok=True)
                    (target/(run+".zip")).write_bytes(data)
    if before != audit(out):
        raise ValueError("archival drift")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("experiment", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    pack(args.experiment, args.out)
