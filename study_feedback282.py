"""Prepare a matched study from released observations, with no ranking or QA data."""
import csv
from io import StringIO
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, save_new
from cpe.studio.tables import catalog
from study_paths274 import MODES, study

NOTES = """# Research log
The same historical orders ran by every listed route at two starting seeds, 71 and 83.
A shipped value of 1 records formal delivery, 0 records no delivery. Calls counts
model inferences. A numeric suffix on a measurement identifies its starting seed.
Only this log is available. These are selected past orders, not a random sample.
"""


def observations():
    source = study()
    require(encode(source) == read(Path("records/e274/paths.json")), "unverified history")
    for trial, run in sorted(source["runs"].items()):
        order, seed = trial.rsplit("-", 1)
        require(str(run["seed"]) == seed, "start")
        for mode in MODES:
            yield order, mode, run["seed"], int(mode in run["delivered"]), run["cost"][mode]["calls"]


def present(rows, request, paired):
    buf = StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    names = ["order_id", "route"]
    fields = ["shipped", "calls"]
    seeds = (71, 83)
    index = {(o, r, s): (d, n) for o, r, s, d, n in rows}
    # Bind the expected panel independently of the supplied (possibly truncated) rows.
    history = decode(read(Path("records/e274/paths.json")))["runs"]
    orders = {key.rsplit("-", 1)[0] for key in history}
    units = sorted((o, r) for o in orders for r in MODES)
    require(len(index) == len(rows) and units and
            set(index) == {(o, r, s) for o, r in units for s in seeds}, "incomplete or duplicate")
    if paired:
        writer.writerow(names + [k+str(s) for k in fields for s in seeds])
        for o, r in units:
            writer.writerow([o, r] + [index[o, r, s][i] for i in range(len(fields)) for s in seeds])
    else:
        writer.writerow(names + ["seed"] + fields)
        writer.writerows(sorted(rows))
    order = dict(kind="investigation", request=request, files={"runs.csv":buf.getvalue(),"notes.md":NOTES})
    # Round trip the actual typed relation read by the installed equipment.
    t = catalog(order)["runs"]
    unpacked = []
    for record in t["rows"]:
        row = dict(zip(t["columns"], record, strict=True))
        for s in seeds if paired else [row["seed"]]:
            suffix = str(s) if paired else ""
            unpacked.append((row["order_id"], row["route"], s, row["shipped"+suffix], row["calls"+suffix]))
    require(sorted(unpacked) == sorted(rows), "change of population or meaning")
    return order


def freeze(path, exam, orders, modes):
    path.mkdir()
    pins, manifest = {}, []
    for key, order in orders.items():
        name = key+".exam.md"
        pins[name] = digest(read(exam/name))
        blob = encode(order)
        save_new(path/(key+".json"), blob)
        manifest.append(dict(key=key, sha256=digest(blob)))
    save_new(path/"manifest.json", encode(dict(modes=modes, orders=manifest)))
    save_new(path/"criteria.json", encode(pins))


def tasks(request):
    rows = list(observations())
    return {key:present(rows, request, paired) for key, paired in (("q1",False),("q2",True))}


if __name__ == "__main__":
    source = Path("examples/e282")
    if len(sys.argv) == 2:
        prep = Path(sys.argv[1])
        freeze(source, prep/"exam", tasks((prep/"request.txt").read_text().strip()), ["prior"])
    else:
        for k, v in tasks(decode(read(source/"q1.json"))["request"]).items():
            require(read(source/(k+".json")) == encode(v), "different material")
        require(len(set(decode(read(source/"criteria.json")).values())) == 1, "different standards")
