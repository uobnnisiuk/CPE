"""Measure whole orders in two isolated, explicitly versioned CPE installations."""
import importlib
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time

from audit_e6 import freeze
from cpe.plant import audit, decode, encode, read, save_new

OLD = "cd39f2703d3f274c525905b0e738ac9742687d1a"
NEW = "c9d928f476356fe8cb31750b7fc1a78d07908dfd"
DATA = Path("examples/e12")
COLUMNS = ("乗車人数", "降車人数", "運賃")


def instructions():
    requests = decode(read(DATA/"orders.json"))
    for arm in ("old", "new"):
        for name, query in requests.items():
            yield arm, name, query, name
    for cycle in range(5):
        for arm in (("old", "new") if cycle % 2 == 0 else ("new", "old")):
            if arm == "old":
                for i, col in enumerate(COLUMNS):
                    yield arm, f"part{cycle}-{i}", f"路線別に{col}の合計を集計してください。", "transit"
            else:
                yield arm, f"all{cycle}", requests["transit"], "transit"


def release(root, ref):
    return importlib.import_module(freeze(root, ref).runtime.__package__.split(".")[0]+".orders.runtime")


def area(arm, name):
    return arm if name in ("transit", "orchard", "journal", "stage") else "repeat-"+arm


def run(dest, root):
    lines = {k: release(root, v) for k, v in (("old", OLD), ("new", NEW))}
    dest.mkdir()
    plants = {k: importlib.import_module(line.__name__.split(".")[0]+".plant").Plant
              for k, line in lines.items()}
    stores = {k: plants[k.removeprefix("repeat-")](dest/k)
              for k in ("old", "new", "repeat-old", "repeat-new")}
    log = []
    for arm, name, request, src in instructions():
        line, attachment = lines[arm], DATA/(src+".csv")
        place = area(arm, name)
        store = stores[place]
        start = time.monotonic_ns()
        summary = line.submit(store, name, request, attachment)
        elapsed = time.monotonic_ns() - start
        path = store.lookup(name)
        audit(path)
        check = time.monotonic_ns()
        if summary["status"] == "Delivered":
            line.verify(path, attachment, request)
        log.append(dict(area=place, name=name, wall_ns=elapsed, replay_ns=time.monotonic_ns()-check))
        print(place, name, summary["status"], summary["reason"], round(elapsed/1e6, 2))
    save_new(dest/"times.json", encode(log))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        run(Path(sys.argv[1]), Path(tmp))
