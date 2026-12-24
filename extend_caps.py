"""Replay only E45–48 limit stops, once per distinct request, without dispatch."""
import argparse
from copy import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from zipfile import ZipFile

from cpe.generative.llama import Local
from cpe.plant import (Guard, Halt, Ledger, Plant, decode, digest, encode, read,
                       require, save_new, version)
from cpe.studio import experience, instruments, work
from cpe.studio.runtime import Sources, Studio, allocation

RECORDS = Path(__file__).resolve().parent / "records"


def capped():
    groups = {}
    for path in sorted(RECORDS.glob("e4[5-8]/*.zip")):
        with ZipFile(path) as archive:
            for name in sorted(archive.namelist()):
                if not name.endswith("/runs/job/events.jsonl"):
                    continue
                raw = archive.read(name)
                manifest = decode(archive.read(name.replace("events.jsonl", "manifest.json")))
                require(digest(raw) == manifest["events.jsonl"], "source ledger drift")
                for line in raw.splitlines():
                    event = decode(line)
                    d = event["details"]
                    if event["event"] != "Inference" or not d.get("response", {}).get("limit"):
                        continue
                    old = d["response"]
                    require(old["output"] == d["maximum"] and old["seed"] == d["seed"], "bad stop")
                    order = instruments.validate(decode(archive.read(name.split("/")[0]+"/input.json")))
                    key = version([d["message"], d["seed"], event["to"]])
                    item = dict(actor=event["to"], node=d["node"], message=d["message"],
                                seed=d["seed"], order=order, original=old)
                    group = groups.setdefault(key, dict(item, sources=[]))
                    require(all(group[k] == v for k, v in item.items()), "inconsistent duplicate")
                    group["sources"].append(dict(archive=str(path.relative_to(RECORDS)), member=name,
                                                 seq=event["seq"], event_sha256=digest(line),
                                                 elapsed_ns=d["elapsed_ns"]))
    require(len(groups) == 7 and sum(len(g["sources"]) for g in groups.values()) == 8,
            "unexpected capped cohort")
    return list(groups.values())


def assess(cell, item, text):
    if item["node"] == "compare":
        try:
            route = decode(text.encode())
        except (Halt, ValueError, RecursionError):
            return dict(json_valid=False, usable=False)
        try:
            experience.choice(route)
        except Halt:
            return dict(json_valid=True, usable=False)
        return dict(json_valid=True, usable=True)
    if item["node"] == "reinterpret":
        return dict(outline_words=len(text.split()),
                    usable=0 < len(text.strip()) <= 2000 and "<|" not in text)
    order = item["order"]
    try:
        candidate = work.content(text, order)
    except Halt:
        return dict(usable=False)
    return dict(incident=cell.tool("L1", work.CHECK, order, candidate))


def extend(cell, item):
    old = item["original"]
    start = time.monotonic_ns()
    cell.log.send("control", "L3", item["actor"], "Extend", sources=item["sources"],
                  request=version(item["message"]), seed=item["seed"])
    # Meter adds the number of preceding calls to its base seed.
    cell.seed = item["seed"] - cell.totals["calls"]
    text = cell.complete(item["actor"], item["node"], item["message"], old["output"])
    event = decode(read(cell.log.path/"events.jsonl").splitlines()[-1])
    d = event["details"]
    new = d["response"]
    require(event["event"] == "Inference" and new["text"] == text and d["maximum"] > old["output"]
            and all(old[k] == new[k] for k in ("seed", "prompt", "input")), "request drift")
    result = dict(sources=item["sources"], actor=item["actor"], node=item["node"],
                  original=old, response=new, maximum=d["maximum"], prefix=text.startswith(old["text"]),
                  inference_ns=d["elapsed_ns"], before=assess(cell, item, old["text"]),
                  after=assess(cell, item, text))
    cell.log.send("observation", "L1", "L3", "Comparison", inference=event["seq"],
                  sources=item["sources"], result=version(result))
    return dict(result, elapsed_ns=time.monotonic_ns()-start)


def run(root):
    plant = Plant(root)
    limits = allocation("room")
    with plant.lock("worker", False), TemporaryDirectory(dir=root) as tmp:
        plant.check()
        start = time.monotonic_ns()
        items = capped()
        stage = copy(plant)
        stage.runs = Path(tmp)
        save_new(stage.runs/"input.json", encode(items))
        db = Ledger(stage, "diagnostic")
        guard = Guard(db, Sources(stage.runs))
        guard.deadline = start / 1e9 + limits["seconds"]
        guard.check()
        with Local("q40") as model:
            cell = Studio(guard, model, "room")
            rows = [extend(cell, item) for item in items]
        with plant.lock("boundary"):
            guard.check()
            db.seal()
            return dict(protocol="extend-caps/1", installation=model.profile, limits=limits,
                        source_sha256=version(items), startup_ns=model.startup_ns,
                        occurrences=sum(len(i["sources"]) for i in items), unique=len(rows),
                        totals=cell.totals, rows=rows, elapsed_ns=time.monotonic_ns()-start)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    print(encode(run(parser.parse_args().root)).decode(), end="")
