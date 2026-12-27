"""Post-seal diagnostic of public library trials from E133 through E166.

Compare each proposal with its recorded base. Separate incomplete comparisons
from fully observed public changes. Public cases alone cannot establish
correctness. The optional E165 exam directory supplies aggregate counts only.
"""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require
from cpe.studio import branching, instruments, workshop
from cpe.studio.work import content
from study_outcome import receipts


def histories():
    for n in range(133, 167):
        era = f"e{n}"
        source, root = Path("examples")/era, Path("records")/era
        manifest = decode(read(source/"manifest.json"))
        orders = {}
        for row in manifest["orders"]:
            key = row["key"]
            raw = read(source/(key+".json"))
            require(digest(raw) == row["sha256"], "order drift")
            order = decode(raw)
            if order["kind"] == "library":
                require(order["linkage"] == "dag/1", "unexpected linkage")
                orders[key] = order
        if not orders:
            continue
        report = decode(read(root/"results.json"))
        require(set(manifest["modes"]) == report["archives"].keys() == report["arms"].keys(),
                "arm coverage")
        for mode in manifest["modes"]:
            require(digest(read(root/(mode+".zip"))) == report["archives"][mode], "archive drift")
            for key, order in orders.items():
                archived, data, _ = receipts(root, mode, key)
                require(archived == order and data and data["attempts"], "missing history")
                grades = report["arms"][mode][key]["grades"]
                selected = None
                for i, draft in enumerate(data["attempts"], 1):
                    require(draft["number"] == i and draft["base"] == selected
                            and draft["selected"] is not None and draft["selected"] in (selected, i),
                            "trial order")
                    selected = draft["selected"]
                    require(grades[f"trial{i}"]["product"] == digest(draft["text"].encode()),
                            "unbound trial")
                    require(draft["trace"] == branching.trace(order, draft["screen"]), "trace drift")
                yield era, mode, key, order, data["attempts"]


def observed(trace):
    return all(r["result"] != "unobserved" for r in trace["conditions"])


def combine(order, base, donor, target):
    # JSON object keys are sorted. Restore the parser's line order before joining.
    parts = branching.files(base["text"], base["trace"]["calls"])
    other = branching.files(donor["text"], donor["trace"]["calls"])
    require(parts == base["units"] and other == donor["units"], "source drift")
    joined = workshop.combine(dict(units=parts), target, other[target])
    text = content(joined, order)
    trace = branching.trace(order, instruments.incident(order, text))
    result = dict(target=target, product=digest(text.encode()), public=None)
    if observed(trace):
        before, after = set(base["trace"]["passed"]), set(trace["passed"])
        result["public"] = dict(cases=len(trace["conditions"]), uses=trace["calls"][target]["uses"],
                                base_passed=sorted(before), passed=sorted(after),
                                gained=sorted(after-before), lost=sorted(before-after))
    return result, text


def independent(exam, products):
    from studio_evidence import criteria, snapshot
    from study_movement153 import outcomes

    source = Path("examples/e165")
    orders = {r["key"]: read(source/(r["key"]+".json"))
              for r in decode(read(source/"manifest.json"))["orders"]}
    bank = snapshot(exam, criteria(source, orders))
    for row, base, text in products:
        require(row["era"] == source.name, "wrong exam")
        key = row["key"]
        order, cases = decode(orders[key]), decode(bank[key+".exam.json"])
        before, after = (outcomes(order, s, cases) for s in (base, text))
        counts = None
        if before is not None and after is not None:
            counts = dict(cases=sum(map(len, cases.values())), base_passed=len(before),
                          passed=len(after), gained=len(after-before), lost=len(before-after),
                          kept=len(before & after))
        row["combined"]["independent"] = counts


def study(exam=None):
    orders, mixed, products = set(), [], []
    arm_runs = 0
    counts = {k: Counter() for k in ("selected", "rejected")}
    incomplete = {k: Counter() for k in counts}
    for era, mode, key, order, book in histories():
        orders.add((era, key))
        arm_runs += 1
        for draft in book[1:]:
            base = book[draft["base"]-1]
            before, after = set(base["trace"]["passed"]), set(draft["trace"]["passed"])
            gained, lost = after-before, before-after
            require(draft["added"] == sorted(gained) and draft["lost"] == sorted(lost),
                    "wrong reference trial")
            decision = "selected" if draft["selected"] == draft["number"] else "rejected"
            change = ("mixed" if gained and lost else "gain_only" if gained else
                      "loss_only" if lost else "flat")
            if not (observed(base["trace"]) and observed(draft["trace"])):
                counts[decision]["unobserved"] += 1
                incomplete[decision][change] += 1
                continue
            counts[decision][change] += 1
            if change != "mixed":
                continue
            names = {r["id"]: r["name"] for r in draft["trace"]["conditions"]}
            up, down = ({names[i] for i in ids} for ids in (gained, lost))
            row = dict(era=era, mode=mode, key=key, draft=draft["number"], base=draft["base"],
                       selected=draft["selected"], gained=sorted(gained), lost=sorted(lost),
                       gained_functions=sorted(up), lost_functions=sorted(down))
            mixed.append(row)
            if up.isdisjoint(down):
                target, = up
                row["combined"], text = combine(order, base, draft, target)
                products.append((row, base["text"], text))
    if exam is not None:
        independent(exam, products)
    return dict(orders=len(orders), arm_runs=arm_runs, proposals=sum(c.total() for c in counts.values()),
                rejected=counts["rejected"].total(), counts=counts, unobserved_witness_changes=incomplete,
                mixed=mixed, cross_function=len(products))


if __name__ == "__main__":
    require(len(sys.argv) <= 2, "expected optional E165 exam directory")
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]) if len(sys.argv) == 2 else None)))
