"""Package only sealed synthetic E8 runs. Operational and hidden data stay outside."""
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED

from cpe.plant import audit, decode, encode, read, require, save_new
from compare_e8 import ARMS, TASKS
from results_e8 import results


def add(z, root, name):
    z.writestr(name, read(root/name))


def pack(root, dest):
    summary = results(root/"final")
    save_new(dest/"results.json", encode(summary))
    products = dest/"products"
    products.mkdir()
    with ZipFile(dest/"traces.zip", "x", compression=ZIP_DEFLATED) as archive:
        for key in ("calibration/pilot.json", "original/bench.json", "search/search.json", "final/settings.json"):
            add(archive, root, key)
        groups = {"calibration": ["pilot-"+t for t in ("pilot", "moss", "violet")],
                  "original": ["original-"+t for t in ("moss", "violet")],
                  "search": [m+"-"+t for t in ("moss", "violet") for m in ("sample", "guide")]}
        for arm in ARMS:
            name = "final/"+arm
            for key in ("timing.jsonl", "grade.json"):
                add(archive, root, name+"/"+key)
            groups[name] = [arm+"-"+t for t in TASKS]
        for group, names in groups.items():
            require(set(names) == {p.name for p in (root/group/"runs").iterdir()}, group)
            for name in names:
                folder = group+"/runs/"+name
                files = audit(root/folder)
                for key in sorted(set(files) | {"manifest.json"}):
                    add(archive, root, folder+"/"+key)
                if name.startswith("integrated-") and summary["runs"][name]["metrics"]["accepted"]:
                    save_new(products/(name+".zip"), read(root/folder/"delivery.zip"))


if __name__ == "__main__":
    pack(*map(Path, sys.argv[1:]))
