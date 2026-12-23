"""Installation-side document orders. Supply independently approved pins for both actions."""
import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import re
from subprocess import SubprocessError

from .assess import verify
from .evidence.planning import MODES
from .evidence.runtime import submit
from .generative.llama import Local
from .plant import Halt, Plant, require, safe_id


def pin(value):
    if not re.fullmatch(r"[0-9a-f]{64}", value):
        raise argparse.ArgumentTypeError("expected a lowercase SHA-256 digest")
    return value


def execute(action, name, order, root, **approval):
    safe_id(name)
    safe_id(approval["review_key"])
    require((approval["policy"] is None) == (approval["expected_policy"] is None),
            "supply policy and expected-policy together")
    model = Local("q40")
    if action == "verify":
        require((root/"runs").is_dir(), "unknown plant")
        return verify(Plant(root).lookup(name), order, model.profile, **approval)
    require(action == "submit", "unknown action")
    plant = Plant(root)
    plant.check()
    with (nullcontext(model) if approval["mode"] == "index" else model) as device:
        return submit(plant, name, order, device, **approval)


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("action", choices=("submit", "verify"))
    cli.add_argument("name", help="local run ID")
    cli.add_argument("order", type=Path)
    cli.add_argument("--root", type=Path, default=Path(".cpe"))
    cli.add_argument("--mode", choices=MODES, required=True)
    cli.add_argument("--review-file", type=Path, required=True, help="QA-only rubric")
    cli.add_argument("--review-pin", type=pin, required=True, help="rubric SHA-256")
    cli.add_argument("--review-key", required=True, help="rubric entry, independent of run ID")
    cli.add_argument("--expected-review", type=pin, required=True, help="approved pin/key/order binding")
    cli.add_argument("--expected-order", type=pin, required=True, help="order file SHA-256")
    cli.add_argument("--policy", type=Path)
    cli.add_argument("--expected-policy", type=pin, help="policy file SHA-256")
    args = cli.parse_args()
    try:
        result = execute(**vars(args))
    except (Halt, OSError, ValueError, LookupError, TypeError, RecursionError, SubprocessError) as exc:
        result = dict(status="Blocked", reason=str(exc) if isinstance(exc, Halt) else type(exc).__name__)
    print(json.dumps(dict(result, action=args.action, id=args.name), ensure_ascii=False))
    return 0 if result["status"] == "Delivered" else 2


if __name__ == "__main__":
    raise SystemExit(main())
