"""A local, opt-in worker. Untrusted input cannot select an arm or endpoint."""
import argparse
import json
import os
from pathlib import Path
import sys

from ..plant import Halt, Plant, audit, decode, digest, read, require
from .plugins import Selection, SINGLE_ONLY, TRANSFER
from .llama import Local
from .runtime import submit
from .verify import verify


def installation(line, attachment):
    # The worker is configured by its owner. An order cannot load a model.
    if line == "default":
        return Local(), Selection()
    station, sep, harness = line.partition("/")
    require(sep and harness in SINGLE_ONLY | {"whole"} and
            "interface" in decode(read(attachment)), "unsupported installation")
    return Local(station), Selection(harness=harness)


def main():
    ap = argparse.ArgumentParser(prog="python3 -m cpe.generative")
    ap.add_argument("action", choices=("submit", "verify"))
    ap.add_argument("id")
    ap.add_argument("--attachment", type=Path, required=True)
    ap.add_argument("--request")
    ap.add_argument("--policy", default="auto")
    args = ap.parse_args()
    attachment = read(args.attachment)
    request = args.request if args.request is not None else decode(attachment)["request"]
    plant = Plant()
    # Only a trusted worker configuration can require extra release checks.
    path = os.getenv("CPE_QA_CONTRACT")
    assurance = None if path is None else Path(path)
    require(assurance is None or assurance.is_absolute(), "QA contract path")
    expected = digest(read(assurance)) if assurance is not None else None
    line = os.getenv("CPE_GENERATIVE_LINE", "default")
    if args.action == "verify" and line.partition("/")[2] not in TRANSFER:
        return verify(plant.lookup(args.id), args.attachment, request, assurance)
    plant.check()
    equipment, choice = installation(line, args.attachment)
    pin = None
    if choice.harness in TRANSFER:
        from ..stock import current
        pin = os.getenv("CPE_STOCK_SHA256")
        require(pin and expected and expected == os.getenv("CPE_QA_SHA256"), "transfer approvals")
        with plant.lock("boundary"):
            current(plant, pin)
    if args.action == "verify":
        return verify(plant.lookup(args.id), args.attachment, request, assurance,
                      plant.root/"stock.json" if pin else None)
    with equipment as model:
        stats = submit(plant, args.id, request, args.attachment, model, policy=args.policy,
                       selection=choice, route="auto" if line == "default" else "single",
                       expected_attachment=digest(attachment), assurance=assurance,
                       expected_assurance=expected, expected_stock=pin)
        stats.update(id=args.id, startup_ns=model.startup_ns)
        if stats["status"] == "Delivered":
            stats.update(delivery="delivery.zip", sha256=audit(plant.lookup(args.id))["delivery.zip"])
        return stats


if __name__ == "__main__":
    try:
        result = main()
    except (Halt, OSError, ValueError, LookupError, TypeError, RecursionError) as e:
        result = dict(status="Blocked", reason=str(e) if isinstance(e, Halt) else type(e).__name__)
    print(json.dumps(result, ensure_ascii=False))
    sys.exit(0 if result["status"] in ("Delivered", "Verified") else 2)
