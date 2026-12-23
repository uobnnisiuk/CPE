"""Archive only the synthetic public trial folder. Never pass an operational ledger."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED

from cpe.plant import audit, decode, read, save_new, require
from results_e7 import ROUTES, results
from release_e7 import MODES


def ledgers(z, folder, names, prefix=""):
    for name in names:
        path = folder/"runs"/name
        for key in sorted(set(audit(path)) | {"manifest.json"}):
            z.writestr(prefix+"runs/"+name+"/"+key, read(path/key))


def pack(trials, out):
    data = results(trials)
    out.mkdir(exist_ok=True)
    export = out/"products"
    export.mkdir()
    save_new(out/"results.json", (json.dumps(data, indent=2, sort_keys=True)+"\n").encode())
    with ZipFile(out/"comparison.zip", "x", compression=ZIP_DEFLATED) as z:
        for arm in ROUTES:
            folder = trials/arm
            for key in ("settings.json", "timing.jsonl", "grade.json"):
                z.writestr(arm+"/"+key, read(folder/key))
            scores = decode(read(folder/"grade.json"))
            ledgers(z, folder, sorted(scores), arm+"/")
            for name, score in scores.items():
                if score["accepted"]:
                    save_new(export/(name+".zip"), read(folder/"runs"/name/"delivery.zip"))


def release(folder, out):
    names = ["release-"+mode for mode in MODES]
    require(set(decode(read(folder/"grade.json"))) == set(names), "release inventory")
    with ZipFile(out/"release.zip", "x", compression=ZIP_DEFLATED) as z:
        for key in ("release.json", "grade.json"):
            z.writestr(key, read(folder/key))
        ledgers(z, folder, names)


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] not in ("comparison", "release"):
        sys.exit("usage: python3 -B pack_e7.py comparison|release INPUT OUTPUT")
    (release if sys.argv[1] == "release" else pack)(Path(sys.argv[2]), Path(sys.argv[3]))
