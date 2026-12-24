"""Exhaustive vote-routing and fault study over historical offers. No new releases."""
import argparse
from itertools import product
from pathlib import Path
from zipfile import ZipFile

from audit_folio import audit_study
from bench_folio import batch
from cpe.folio.allocation import assign
from cpe.plant import decode, digest, encode, read, require, save_new
from cpe_front.joint import cards, expand
from grade_e32 import attest


def compare(rows, pair, held):
    subjects = [rows[m["id"]] for m in pair["members"]]
    # Reconstruct each member's ordered rows using text identity, without relying on
    # any of the dispatcher's uses or local IDs in constructing the expected answer.
    def keys(card):
        source = {s["id"]: (s["origin"], s["text"]) for s in card["sources"]}
        return [[(q["heading"], q["question"], source[ref]) for ref in row]
                for q, row in zip(card["sections"], card["offers"], strict=True)]
    canonical = {s["id"]: (s["origin"], s["text"]) for s in pair["sources"]}
    checks = [(q["heading"], q["question"], canonical[q["source"]]) for q in pair["checks"]]
    positions = {k: i for i, k in enumerate(checks)}
    identities = [keys(c) for c in subjects]
    require(set(positions) == {k for table in identities for row in table for k in row}
            and len(positions) == len(checks) <= 12, "coverage or exercise scope")
    count = spans = 0
    for flags in product((False, True), repeat=len(checks)):
        old = [[[flags[positions[key]] for key in row] for row in table] for table in identities]
        new = expand(pair, list(flags))
        require(new == old, "changed independent decision")
        count += 1
        # Flip just one judgement from an artificial all-yes reference, never release.
        if flags.count(False) == 1:
            denied = sum(assign(c["offers"], marks) is None for c, marks in zip(subjects, new, strict=True))
            spans += denied == 2
    if held is not None:
        truth = {}
        for c, table in zip(subjects, identities, strict=True):
            order = {k: c[k] for k in ("title", "request", "sections", "sources")}
            marks = attest(order, c["offers"], held[c["id"]])
            for row, values in zip(table, marks, strict=True):
                for key, ok in zip(row, values, strict=True):
                    require(truth.setdefault(key, ok) == ok, "inconsistent reference judgements")
        for c, marks in zip(subjects, expand(pair, [truth[k] for k in checks]), strict=True):
            require(assign(c["offers"], marks) == c["expected"], "decision drift")
    return dict(members=[c["id"] for c in subjects], checks=len(checks),
                logical=sum(len(r) for t in identities for r in t), vectors=count,
                dual_blocks=spans, historical_allocations=sum(c["expected"] is not None for c in subjects))


def study(arm, orders, held):
    queue, rows = [], {}
    with ZipFile(f"records/e33/{arm}.zip") as archive:
        for rank, (key, raw) in enumerate(orders.items()):
            def get(path):
                return decode(archive.read(key+"/runs/"+path+".json"))
            meta = decode(archive.read(key+".json"))
            card = dict(**decode(raw), id=key, pin=meta["checkpoint"], rev=1, until=100+rank,
                        offers=get("prepare/g3")["offers"], fixed=get("prepare/g2")["fixed"])
            queue.append(("desk", card))
            rows[key] = dict(card, expected=get("job/review")["chosen"])
    groups = [compare(rows, p, held) for p in cards(queue)]
    prior = sum(len(row) for _, card in queue for i, row in enumerate(card["offers"], 1)
                if f"q{i}" not in card["fixed"])
    return dict(groups=groups, orders=len(queue), prior=prior,
                proposed=prior-sum(p["logical"]-p["checks"] for p in groups))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--held", type=Path)
    cli.add_argument("--capture", action="store_true")
    args = cli.parse_args()
    audit_study(33, args.held)
    orders, pin = batch(33)
    require(not args.held or digest(read(args.held)) == pin, "changed criteria")
    rubric = decode(read(args.held)) if args.held else None
    data = {arm: study(arm, orders, rubric) for arm in ("fresh", "reuse")}
    target = Path("records/e37/scope.json")
    if args.capture:
        require(rubric, "independent regrade required")
        save_new(target, encode(data))
    require(encode(data) == read(target), "historical results changed")
    print("PASS E37 historical mappings and synthetic disruptions", "+ private regrade" if args.held else "")
