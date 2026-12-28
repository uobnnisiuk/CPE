"""Offline E179 report. Run after studio_evidence has verified the sealed cohort.

The unit for a comparison is one order at one starting seed. Missing independent
grades stay unknown. No shipment is an observed release outcome even then.
Lost and rescued concern changes from the first draft within the run. Gains
and losses compare shipments between runs, always candidate minus reference.
Wall and CPU include production and replay. The independent exam is separate.
"""
from itertools import combinations
from pathlib import Path
import sys
from zipfile import ZipFile

from bench_playbook import schedule
from cpe.plant import decode, digest, encode, read, require, version
from study_capacity176 import compare, measure, totals


SEEDS = {"a": 71, "b": 83}
STYLES = {"base": ("free", "plain", "work", "trait", "phase"),
          "mid": ("plain", "phase"), "large": ("plain",)}
GROUPS = {model+style: (model, style) for model in STYLES for style in STYLES[model]}
MODES = [g+"a" for g in GROUPS] + [g+"b" for g in reversed(GROUPS)]


def summarize(rows):
    result = totals(rows)
    # Do not infer a regression from an interruption or missing final grade.
    result.update(
        lost=sum(r["first"] is True and r["final"] is False for r in rows),
        lost_after_pass=sum(r["any"] is True and r["final"] is False for r in rows),
        first_pass_not_delivered=sum(r["first"] is True and not r["delivered"] for r in rows),
        rescued=sum(r["first"] is False and r["delivered"] for r in rows))
    return result


def contrasts():
    for model, styles in STYLES.items():
        for style in styles:
            if style != "plain":
                yield model+"plain", model+style
    # Compare the two types of added text and switching vs fixed instructions.
    yield from combinations(("basework", "basetrait", "basephase"), 2)
    for left, right in combinations(STYLES, 2):
        for style in STYLES[left]:
            if style in STYLES[right]:
                yield left+style, right+style


def paired(orders, signatures, counts, reference, candidate):
    gains, losses, matched, rescued = [], [], [], []
    for key, order in orders.items():
        a, b = (order["arms"][m] for m in (reference, candidate))
        first = compare([signatures[key, m] for m in (reference, candidate)])
        same = all(value is True for value in first.values())
        if same:
            matched.append(key)
        if b["delivered"] and not a["delivered"]:
            gains.append(key)
            if same and a["first"] is False and b["first"] is False:
                rescued.append(key)
        if a["delivered"] and not b["delivered"]:
            losses.append(key)
    before, after = (counts[m]["resources"] for m in (reference, candidate))
    delta = {name: after[name]-before[name] for name in
             ("calls", "tools", "operations", "input_tokens", "output_tokens", "tokens")}
    for name in ("wall", "cpu"):
        delta[name+"_seconds"] = (after[name+"_ns"]-before[name+"_ns"])/10**9
    return dict(reference=reference, candidate=candidate, gains=gains, losses=losses,
                delivered_delta=len(gains)-len(losses), matched_first=matched,
                rescued_from_matched_first=rescued, resource_delta=delta)


def aggregate(orders, signatures):
    runs = [r for o in orders.values() for r in o["arms"].values()]
    counts = {m: summarize([o["arms"][m] for o in orders.values()]) for m in MODES}
    overall = summarize(runs)
    groups = {}
    for group, (model, style) in GROUPS.items():
        modes = [group+s for s in SEEDS]
        summary = summarize([o["arms"][m] for o in orders.values() for m in modes])
        delivered = [{k for k, o in orders.items() if o["arms"][m]["delivered"]} for m in modes]
        both, either = sorted(set.intersection(*delivered)), sorted(set.union(*delivered))
        summary.update(model=model, style=style, both=both, either=either,
                       delivered_both=len(both), delivered_either=len(either))
        groups[group] = summary
    pairs = {str(seed): [paired(orders, signatures, counts, a+s, b+s) for a, b in contrasts()]
             for s, seed in SEEDS.items()}
    for key, order in orders.items():
        order["first_within_model"] = {
            str(seed): {model: compare([signatures[key, model+style+s] for style in styles])
                        for model, styles in STYLES.items() if len(styles)>1}
            for s, seed in SEEDS.items()}
        order["first_across_models"] = {
            str(seed): compare([signatures[key, model+"plain"+s] for model in STYLES])
            for s, seed in SEEDS.items()}
    # Convert only after all integer additions and paired subtractions.
    for row in [*runs, *counts.values(), *groups.values(), overall]:
        resources = row["resources"]
        for name in ("wall", "cpu", "production", "verification"):
            resources[name+"_seconds"] = resources.pop(name+"_ns") / 10**9
    return dict(orders=orders, totals=counts, combined=groups, paired=pairs, overall=overall)


def report(root):
    campaign = decode(read(root/"campaign.json"))
    results = decode(read(root/"results.json"))
    arms = results["arms"]
    require(campaign["modes"] == MODES and set(MODES) == arms.keys() == results["archives"].keys(),
            "arm coverage")
    keys = sorted(arms[MODES[0]])
    require(len(keys)==3, "order count")
    sequence = schedule(MODES, keys)
    orders = {key: dict(arms={}) for key in keys}
    models, limits, inputs, signatures = {}, {}, {}, {}
    for mode in MODES:
        model, _ = GROUPS[mode[:-1]]
        path = root/(mode+".zip")
        require(digest(read(path)) == results["archives"][mode] and arms[mode].keys() == orders.keys(),
                "archive or order coverage")
        with ZipFile(path) as archive:
            for key in keys:
                row, sig, pin, kind, objective = measure(
                    root, archive, campaign["cohort"], mode, key, arms[mode][key])
                require(kind == "design" and pin == inputs.setdefault(key, pin), "unmatched order")
                require(row["sequence"] == sequence[mode, key] and
                        objective["seed"] == SEEDS[mode[-1]], "schedule or seed drift")
                profile, caps = objective["installation"], objective["limits"]
                require(profile == models.setdefault(model, profile)
                        and caps == limits.setdefault(mode, caps) and caps["calls"] == 5,
                        "installation or budget drift")
                orders[key]["arms"][mode] = row
                signatures[key, mode] = sig
    require(len({p["model_sha256"] for p in models.values()}) == len(STYLES), "duplicate models")
    require(len({version(v) for v in limits.values()}) == 1, "unequal budgets")
    return dict(kind="design", seeds=SEEDS, models=models, limits=limits,
                **aggregate(orders, signatures))


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]))))
