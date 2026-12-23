"""Publish only complete, independently scored research cohorts (no evaluator fixtures)."""
import argparse
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from audit_e20 import CONTROLLERS
from cpe.plant import audit, read, save_new


def pack(era, root, dest):
    products = dest/"products"
    products.mkdir(parents=True)
    modes = ("passive", "active") if era == 22 else CONTROLLERS[era]
    for mode in modes:
        here = root/mode
        (dest/mode).mkdir()
        with ZipFile(dest/mode/"traces.zip", "x") as out:
            for name in ("grade.json", "times.json"):
                out.writestr(ZipInfo(name), read(here/name), compress_type=ZIP_DEFLATED)
            if era == 22:
                for folder in ("orders", "queries"):
                    for src in sorted((here/folder).glob("*.json")):
                        out.writestr(ZipInfo(str(src.relative_to(here))), read(src),
                                     compress_type=ZIP_DEFLATED)
                for folder in (".intake-ask", ".intake-bind"):
                    for attempt in sorted((here/folder).iterdir()):
                        for name in sorted([*audit(attempt), "manifest.json"]):
                            src = attempt/name
                            out.writestr(ZipInfo(str(src.relative_to(here))), read(src),
                                         compress_type=ZIP_DEFLATED)
            for run in sorted((here/"runs").iterdir()):
                for name in sorted([*audit(run), "manifest.json"]):
                    src = run/name
                    out.writestr(ZipInfo(str(src.relative_to(here))), read(src), compress_type=ZIP_DEFLATED)
                    if name == "delivery.zip":
                        save_new(products/f"{mode}-{run.name}.zip", read(src))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("era", type=int, choices=[*CONTROLLERS, 22])
    p.add_argument("root", type=Path)
    p.add_argument("dest", type=Path)
    pack(**vars(p.parse_args()))
