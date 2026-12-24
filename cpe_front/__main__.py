"""Initialize a new trial console or serve it on loopback."""
import argparse
from pathlib import Path
import sys

from cpe.plant import Halt, encode
from .web import initialize, make_server


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = cli.add_subparsers(dest="command", required=True)
    for mode in ("init", "serve"):
        cmd = commands.add_parser(mode)
        cmd.add_argument("--root", type=Path, required=True)
        if mode == "serve":
            cmd.add_argument("--port", type=int, default=8765)
            cmd.add_argument("--fifo", action="store_true", help="全注文を単一の待ち行列で処理する")
    args = cli.parse_args()
    try:
        if args.command == "init":
            print(encode(initialize(args.root)).decode(), end="")
        else:
            with make_server(args.root, args.port, lanes=not args.fifo) as server:
                print(f"http://{server.authority}/", flush=True)
                try:
                    server.serve_forever()
                except KeyboardInterrupt:
                    pass
        return 0
    except (Halt, ValueError, LookupError, TypeError, OSError, OverflowError):
        print("起動できません。専用領域の初期化・権限・二重起動とポートを確認してください。", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
