"""Offline administration. Run only with installation-side paths and independently approved hashes."""
import argparse
from pathlib import Path
from time import monotonic_ns

from . import stock
from .experience import acquire
from .generative.verify import verify
from .plant import Halt, Plant, audit, decode, digest, encode, read, require, save_new, version


def issue(out, proposal, review, edition, start):
    out.mkdir(mode=0o700)
    for name, doc in (("proposal", proposal), ("review", review), ("edition", edition)):
        save_new(out/(name+".json"), encode(doc))
    save_new(out/"cost.json", encode(dict(offline_ns=monotonic_ns()-start, inference_calls=0)))
    return version(edition)


def propose(run, order, qa, receipt, approved_receipt, out, parent=None, approved_parent=None):
    """For one current-version order. No held inputs enter production or IMP.

    The independent evaluator supplies a pinned map from run ID to verdict
    with the E9 grade fields. The run manifest binds every dependency.
    """
    start = monotonic_ns()
    receipt_bytes = read(receipt)
    require(digest(receipt_bytes) == approved_receipt, "unapproved independent assessment")
    grade = decode(receipt_bytes)[run.name]
    seal = digest(read(run/"manifest.json"))
    require(grade["manifest"] == seal and grade["accepted"] is True and grade["delivered"] is True
            and grade["false_accept"] is False and grade["inconclusive"] is False
            and grade["status"] == "Delivered" and grade["public"] == grade["private"] == "Pass"
            and grade["public_checked"] == 5 and grade["private_checked"] >= 24
            and stock.pin(grade["private_hash"]), "insufficient independent acceptance")
    prior = None
    if parent is not None:
        raw = read(parent)
        require(digest(raw) == approved_parent, "parent approval")
        prior = stock.validate(decode(raw))
    else:
        require(approved_parent is None, "missing edition")
    original = audit(run)
    g1 = decode(read(run/"g1.json"))
    ac = g1["ac"][-1]
    require(ac["contract"] == "examples/1" and ac["count"] == 17, "qualification checks required")
    bound = "stock" in g1["inputs"]
    require(not bound or (prior and g1["inputs"]["stock"] == approved_parent),
            "wrong source generation")
    product = verify(run, order, g1["request"], qa, parent if bound else None)
    graph = decode(read(run/"g2.json"))
    require(graph["route"] == "synthesis" and grade["task"] == decode(read(run/"summary.json"))["task"],
            "ineligible source")
    row = dict(grade, delivery=product["package"], terms=graph["revisions"][-1]["terms"],
               qa_checked=ac["count"], approval=ac["approval"])
    result = acquire([(order, qa, run, row, approved_receipt)], prior)
    require(audit(run) == original and digest(read(run/"manifest.json")) == seal, "changed source")
    return issue(out, *result, start)


def withdraw(parent, approved_parent, ids, reason, out):
    start = monotonic_ns()
    raw = read(parent)
    require(digest(raw) == approved_parent and reason.strip(), "invalid withdrawal")
    book = stock.validate(decode(raw))
    proposal = dict(parent=approved_parent, ids=sorted(set(ids)), reason=reason)
    review = dict(action="withdraw", proposal=version(proposal))
    edition = stock.edition(book, {}, version(review), ids)
    return issue(out, proposal, review, edition, start)


def activate(root, candidate, approved):
    return stock.install(Plant(root), candidate, approved)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(required=True)
    for name, action in (("propose", propose), ("withdraw", withdraw)):
        cmd = commands.add_parser(name)
        cmd.set_defaults(action=action)
        cmd.add_argument("--parent", type=Path, required=name == "withdraw")
        cmd.add_argument("--approved-parent", required=name == "withdraw")
        cmd.add_argument("--out", type=Path, required=True)
        if name == "withdraw":
            cmd.add_argument("--reason", required=True)
            cmd.add_argument("ids", nargs="+")
        else:
            for path in ("run", "order", "qa", "receipt"):
                cmd.add_argument("--"+path, type=Path, required=True)
            cmd.add_argument("--approved-receipt", required=True)
    cmd = commands.add_parser("activate")
    cmd.set_defaults(action=activate)
    cmd.add_argument("--root", type=Path, required=True)
    cmd.add_argument("--candidate", type=Path, required=True)
    cmd.add_argument("--approved", required=True)
    args = vars(cli.parse_args())
    action = args.pop("action")
    try:
        print(action(**args))
    except (Halt, ValueError, LookupError, OSError, AttributeError, TypeError, RecursionError) as exc:
        cli.error(str(exc) if isinstance(exc, Halt) else type(exc).__name__)


if __name__ == "__main__":
    main()
