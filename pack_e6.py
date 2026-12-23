"""Publish only the allowlisted, sealed records of the synthetic E6 study."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED

from cpe.plant import audit, save_new, read
from results_e6 import ARMS, results


def pack(root, output):
    data = results(root)
    output.mkdir(exist_ok=True)
    save_new(output/"results.json", (json.dumps(data, indent=2, sort_keys=True)+"\n").encode())
    for suite, arms in ARMS.items():
        with ZipFile(output/(suite+".zip"), "x", compression=ZIP_DEFLATED) as z:
            for arm in arms:
                dest = root/suite/arm
                for name in ("settings.json", "timing.jsonl", "grade.json"):
                    z.writestr(arm+"/"+name, read(dest/name))
                for p in sorted((dest/"runs").iterdir()):
                    files = set(audit(p)) | {"manifest.json"}
                    for name in sorted(files):
                        z.writestr(arm+"/runs/"+p.name+"/"+name, read(p/name))
                    if data[suite]["runs"][p.name]["metrics"]["accepted"]:
                        products = output/"products"
                        products.mkdir(exist_ok=True)
                        save_new(products/(p.name+".zip"), read(p/"delivery.zip"))
        print(suite, "archived")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python3 -B pack_e6.py TRIAL_DIR OUTPUT_DIR")
    pack(*map(Path, sys.argv[1:]))
