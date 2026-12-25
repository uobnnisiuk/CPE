"""Offline gate sensitivity only. Never submit a variant to production or review."""
from pathlib import Path
import sys
from zipfile import ZipFile
from cpe.plant import decode, digest, encode, require
from cpe.studio.inspection import inspect
from cpe.studio.instruments import incident
from exam_studio import evaluate


def observe(order, text):
    return dict(public=incident(order,text), runtime=inspect(order,text),
                examiner=evaluate(order,text))


def study(root):
    rows = {}
    for mode, cohort in decode((root/"results.json").read_bytes())["arms"].items():
        with ZipFile(root/(mode+".zip")) as z:
            order = decode(z.read("writing/input.json"))
            selected = decode(z.read("writing/runs/job/g3.json"))["material"]["current"]
            current = cohort["writing"]["grades"]["current"]
            original = observe(order,selected)
            require(current["product"]==digest(selected.encode()) and
                    original["runtime"]==decode(z.read("writing/runs/job/evidence.json"))["result"]
                    and original["examiner"]==current["technical"], "gate drift")
            alternative = selected.replace("£","GBP ")
            fixture = dict(order, files={k:v.replace("£","GBP ") for k,v in order["files"].items()})
            rows[mode] = dict(original=original, symbols=selected.count("£"),
                              affected_files=sorted(k for k,v in order["files"].items() if "£" in v),
                              both_changed=observe(fixture,alternative),
                              variant=digest(alternative.encode()),
                              variant_checks=observe(order,alternative))
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path("records/e90"))))
