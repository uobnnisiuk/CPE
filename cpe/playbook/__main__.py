"""Trusted local entry point. The result is a plan, never a command to external services."""
import argparse
from pathlib import Path
from .runtime import MODES, produce, verify
from ..plant import read


def main():
    cli = argparse.ArgumentParser(allow_abbrev=False, description=__doc__)
    cli.add_argument("command", choices=("produce", "verify"))
    cli.add_argument("order", type=Path)
    cli.add_argument("workspace", type=Path)
    cli.add_argument("--mode", choices=MODES, required=True)
    args = cli.parse_args()
    raw = read(args.order)
    if args.command == "produce":
        args.workspace.mkdir(mode=0o700, parents=True)
        produce(args.workspace, raw, args.mode)
    stats = verify(args.workspace, raw, args.mode)
    print(stats["status"], stats["reason"])
    if stats["status"] != "Delivered":
        return 1
    print((args.workspace/"runs/job/policy.json").as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
