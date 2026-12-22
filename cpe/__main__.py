"""One-shot local CLI. All outputs stay in .cpe/runs."""
import argparse
import json
from pathlib import Path
import sys

from .line import Recipe, run
from .meta import experiment
from .plant import Halt, Plant, audit, decode, read


def main():
    parser = argparse.ArgumentParser(prog="python3 -m cpe")
    cmds = parser.add_subparsers(dest="cmd", required=True)
    for cmd in ("run", "trial"):
        sub = cmds.add_parser(cmd)
        sub.add_argument("name")
        sub.add_argument("order", type=Path)
        sub.add_argument("gold", type=Path)
        if cmd == "run":
            sub.add_argument("--previous")
            sub.add_argument("--strategy", choices=("title-first", "coverage"), default="title-first")
        else:
            sub.add_argument("--source", required=True)
    cmds.add_parser("audit").add_argument("name")
    for name in ("stop", "resume", "status"):
        cmds.add_parser(name)
    a = parser.parse_args()
    plant = Plant()
    if a.cmd == "run":
        result = run(plant, a.name, a.order, a.gold, Recipe(strategy=a.strategy), previous=a.previous)
    elif a.cmd == "trial":
        result = experiment(plant, a.name, a.source, a.order, a.gold)
    elif a.cmd == "audit":
        path = plant.lookup(a.name)
        result = dict(files=audit(path), summary=decode(read(path / "summary.json")))
    else:
        if a.cmd == "stop":
            plant.stop()
        if a.cmd == "resume":
            plant.resume()
        result = dict(stopped=plant.stop_file.exists())
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0 if result.get("status", "Delivered") == "Delivered" else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (Halt, OSError, ValueError) as err:
        print("Blocked", err, file=sys.stderr)
        sys.exit(2)
