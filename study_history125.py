"""First paired orders, E100–124. Read public receipts only, without replay or rescoring.

Run from the project root. Order identity is the SHA-256 of the entire public
order file, including attachments. This does not establish semantic novelty.
"""
from collections import Counter, defaultdict
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require
from study_e102_series import audit_order


def orders(source, plan):
    for row in plan["orders"]:
        key, signature = row["key"], row["sha256"]
        raw = read(source / (key + ".json"))
        require(digest(raw) == signature, "public order changed")
        yield key, signature, raw


def examine(root, key, signature, mode, record, summary, trials, axes):
    settings, first_call, _ = audit_order(root, key, signature, mode, record, summary)
    grades = record["grades"]
    steps = [t["step"] for t in trials]
    require(steps == list(range(1, len(trials) + 1)) and
            set(grades) == {"first", "current", *(f"trial{i}" for i in steps)}, "drafts")
    require(grades["current"] == grades["trial" + str(trials[-1]["selected"])] and
            summary["first"] == grades["first"]["passed"] and
            summary["current"] == grades["current"]["passed"], "selection")
    accepted, products = [], {}
    for trial in trials:
        grade = grades["trial" + str(trial["step"])]
        product, verdict = grade["product"], grade["technical"]["verdict"]
        if axes is not None:
            require(grade["votes"] == axes[product]["accept"], "votes")
            passed = verdict == "Review" and grade["votes"] == [True, True]
        else:
            passed = verdict == "Pass"
        require(passed == trial["passed"] == grade["passed"], "acceptance")
        if passed:
            accepted.append(trial["step"])
        products[product] = verdict
    sent = bool(record["file"])
    require(sent == (record["usage"]["status"] == "Review" and summary["current"]), "dispatch")
    if sent:
        product = root / "products" / mode / key / "runs/dispatch" / record["file"]
        require(digest(read(product)) == grades["current"]["product"], "delivery hash")
    usage = record["usage"]
    run = dict(mode=mode, delivered=sent, qualified=accepted, drafts=len(steps),
               calls=usage["calls"], tokens=usage["input_tokens"] + usage["output_tokens"],
               elapsed_ns=record["elapsed_ns"])
    return (settings, first_call, grades["first"]), run, products


def report():
    seen = {}
    # All public order manifests preceding E100, including development and repeat sets.
    for manifest in sorted(Path("examples").glob("e[0-9][0-9]*/manifest.json")):
        source = manifest.parent
        if source.name[3:4].isdigit():
            continue
        for key, signature, _ in orders(source, decode(read(manifest))):
            seen.setdefault(signature, f"{source.name}/{key}")

    fresh, repeats = {}, {}
    totals, unmatched = Counter(), Counter()
    groups, costs = defaultdict(Counter), defaultdict(Counter)
    for n in range(100, 125):
        if n == 120:  # E116 validation only, no new campaign.
            continue
        era = f"e{n}"
        source, root = Path("examples") / era, Path("records") / era
        plan = decode(read(source / "manifest.json"))
        results = decode(read(root / "results.json"))
        comparison = decode(read(root / "comparison.json"))["orders"]
        curves = decode(read(root / "curve.json"))["arms"]
        modes = plan["modes"]
        require(modes == decode(read(root / "campaign.json"))["modes"] and
                set(modes) == results["archives"].keys() == results["arms"].keys(), "arms")
        for mode in modes:
            require(digest(read(root / (mode + ".zip"))) == results["archives"][mode], "archive")
        for key, signature, raw in orders(source, plan):
            label = f"{era}/{key}"
            if signature in seen:
                repeats[label] = seen[signature]
                continue
            seen[signature] = label
            kind = decode(raw)["kind"]
            require(kind in ("argument", "library"), "kind")
            axes = decode(read(root / "axes.json"))["products"] if kind == "argument" else None
            # E121 compares modeling to catalog on the same equipment. Openlab
            # is an extra arm assessing availability of that equipment.
            roles = ["control", "proposal"]
            if n == 121:
                require(modes == ["openlab", "catalog", "modeling"], "E121 arms")
                roles.insert(0, "extra")
            runs, signatures, products = {}, [], {}
            for role, mode in zip(roles, modes, strict=True):
                check, run, drafts = examine(root, key, signature, mode, results["arms"][mode][key],
                                             comparison[key][mode], curves[mode][key]["trials"], axes)
                signatures.append(check)
                runs[role] = run
                costs[role].update({k: run[k] for k in ("calls", "tokens", "elapsed_ns", "drafts")})
                costs[role].update(runs=1, delivered=int(run["delivered"]),
                                   missed=int(bool(run["qualified"]) and not run["delivered"]))
                if role != "extra":
                    products.update(drafts)
            require(all(s == signatures[0] for s in signatures), "different settings or initial draft")
            initial = signatures[0][2]
            a, b = (runs[r]["delivered"] for r in ("control", "proposal"))
            outcome = dict(orders=1, first=int(initial["passed"]), both=int(a and b),
                           control_only=int(a and not b), proposal_only=int(b and not a),
                           neither=int(not a and not b),
                           rescue=int(not initial["passed"] and not a and b))
            totals.update(outcome)
            group = next(end for end in (106, 113, 119, 124) if n <= end)
            groups[f"through_e{group}"].update(outcome)
            if not (a or b):
                unmatched[kind] += 1
                unmatched[kind + "_distinct_drafts"] += len(products)
                if axes is not None:
                    for axis in ("correct", "explanation", "coverage", "useful"):
                        votes = [sum(axes[p][axis]) for p in products]
                        unmatched[axis + "_both_yes_drafts"] += votes.count(2)
                        unmatched[axis + "_both_yes_orders"] += int(2 in votes)
                        unmatched[axis + "_all_both_no_orders"] += int(not any(votes))
            fresh[label] = dict(sha256=signature, kind=kind, first=initial["passed"],
                                first_technical=initial["technical"]["verdict"], **runs)
    return dict(totals=totals, groups=groups, costs=costs, neither_delivered=unmatched,
                first_orders=fresh, previously_seen=repeats)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(report()))
