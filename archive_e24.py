"""Select only public ledgers, supplemental QA, verdicts and the delivered products."""
import argparse
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from audit_e24 import CONTROLLERS
from cpe.plant import audit, read, save_new


def pack(era, root, dest):
    products = dest/"products"
    products.mkdir(parents=True)
    for mode in CONTROLLERS[era]:
        src = root/mode
        (dest/mode).mkdir()
        with ZipFile(dest/mode/"traces.zip", "x") as out:
            def store(path):
                out.writestr(ZipInfo(str(path.relative_to(src))), read(path), compress_type=ZIP_DEFLATED)

            for name in ("grade.json", "times.json"):
                store(src/name)
            for run in sorted((src/"runs").iterdir()):
                store(src/"qa"/(run.name+".json"))
                for name in sorted([*audit(run), "manifest.json"]):
                    store(run/name)
                    if name == "delivery.zip":
                        save_new(products/f"{mode}-{run.name}.zip", read(run/name))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("era", type=int, choices=CONTROLLERS)
    p.add_argument("root", type=Path)
    p.add_argument("dest", type=Path)
    pack(**vars(p.parse_args()))
