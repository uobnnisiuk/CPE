"""A sealed rerun of one known G1 without hints. No release path."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

from bench_playbook import extract
from bench_studio import run
from cpe.plant import decode, digest, encode, read, require, save_new
from cpe.studio.design import read_design
from cpe.studio.lineage import Lineage
from study_translation177 import use
from study_workshop import ordered
from studio_evidence import campaigns

MODES = ["base"+k+"a" for k in ("plain","work","trait","phase")]


def prepare(directory):
    source = Path("examples/e177")
    original, = [r for r in decode(read(source/"manifest.json"))["orders"] if r["key"]=="f2"]
    raw = read(source/"f2.json")
    require(digest(raw)==original["sha256"],"different order")
    save_new(directory/"f2.json",raw)
    save_new(directory/"manifest.json",encode(dict(modes=MODES,orders=[original])))
    return {"f2":raw}


def export(folder,target):
    with TemporaryDirectory() as tmp:
        src = Path(tmp)
        prepare(src)
        _, archives = campaigns(src,folder,{})
        target.mkdir(mode=0o700,parents=True)
        for m,raw in archives.items():
            save_new(target/(m+".zip"),raw)
        save_new(target/"campaign.json",read(folder/"campaign.json"))


def report(target):
    with TemporaryDirectory() as tmp:
        src = Path(tmp)
        orders = prepare(src)
        order = decode(orders["f2"])
        root = src/"run"
        root.mkdir()
        save_new(root/"campaign.json",read(target/"campaign.json"))
        for m in MODES:
            extract(read(target/(m+".zip")),root/m,orders)
        sealed = {}
        _, archives = campaigns(src,root,sealed)
        result = {}
        for (mode,key),(room,ticket,stats,data) in sealed.items():
            require(digest(archives[mode])==digest(read(target/(mode+".zip"))),"archive")
            logs = [e["details"] for e in map(decode,read(room/"runs/job/events.jsonl").splitlines())
                    if e["event"]=="Inference"]
            rows = ordered(Lineage(**data["trial_graph"])) if data and "trial_graph" in data else []
            results = [n["value"]["result"]["status"] for n in rows if n["kind"]=="formulation"]
            result[mode] = dict(archive=digest(archives[mode]),first=use(read_design(order,data["first"]))
                    if data else None, retained=use(read_design(order,data["current"]))
                    if data and "current" in data else None,
                    statuses=results, nodes=[c["node"] for c in logs],
                    prompts=[c.get("response",{}).get("prompt") for c in logs],
                    wall_ns=ticket["elapsed_ns"], usage=stats)
        return result


if __name__=="__main__":
    action, raw, *args = sys.argv[1:]
    folder = Path(raw)
    if action=="run":
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            prepare(directory)
            run(directory,folder,MODES,resume=folder.exists())
    elif action=="export":
        export(folder,Path(args[0]))
    elif action=="check":
        sys.stdout.buffer.write(encode(report(folder)))
    else:
        raise ValueError(action)
