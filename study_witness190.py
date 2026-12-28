"""Compare sealed E190 libraries after studio_evidence check.

Public screens and measurements are observations on a specific version. An
output change does not validate a prediction. The extra isolated replays below
occur after sealing and lie outside the production and verification meters.
"""
from pathlib import Path
import sys
from zipfile import ZipFile

from bench_playbook import schedule
from cpe.plant import decode, digest, encode, read, require
from cpe.studio.lineage import Lineage
from study_candidates182 import delivery
from study_capacity176 import compare, measure
from study_capacity179 import SEEDS, paired, summarize
from study_outcome import receipts
from study_reach160 import exposure
from study_scope163 import replay
from study_workshop import ordered


MODES = ["baseunita", "basewitnessa", "basewitnessb", "baseunitb"]
KEYS = ["q1", "q2"]


def trace(order, data, calls):
    if not data:
        return None
    # Bind each measured row to the active source, input, function and repair.
    experiments = exposure(order, data, calls)
    reports = [n["value"]["report"] for n in ordered(Lineage(**data["trial_graph"]))
               if n["kind"] == "intervention-result"]
    drafts = data["attempts"]
    for exp, report in zip(experiments, reports, strict=True):
        exp["hypothesis"] = report["hypothesis"]
        if "proposed" not in exp:
            continue
        proposal = drafts[exp["proposed"]-1]
        active = drafts[exp["adopted"]-1]
        base = drafts[exp["draft"]-1]
        require(proposal["base"] == base["number"] and proposal["selected"] == active["number"],
                "different intervention base or retention")
        exp.update(impact=proposal["actual"], retained=sorted(
            name for name, ref in active["sources"].items() if base["sources"].get(name) == ref))
        exp["after_seal"] = replay(report["runs"], proposal, active)
    return experiments


def report(root):
    campaign = decode(read(root/"campaign.json"))
    results = decode(read(root/"results.json"))
    arms = results["arms"]
    require(campaign["modes"] == MODES and arms.keys() == set(MODES) == results["archives"].keys(),
            "arm coverage")
    sequence = schedule(MODES, KEYS)
    orders = {key: dict(arms={}, pairs={}) for key in KEYS}
    signatures, inputs, shared = {}, {}, {}
    for mode in MODES:
        path = root/(mode+".zip")
        require(digest(read(path)) == results["archives"][mode] and arms[mode].keys() == set(KEYS),
                "archive or order coverage")
        with ZipFile(path) as archive:
            for key in KEYS:
                row, sig, pin, kind, objective = measure(
                    root, archive, campaign["cohort"], mode, key, arms[mode][key])
                require(kind == "library" and pin == inputs.setdefault(key, pin)
                        and row["sequence"] == sequence[mode, key]
                        and objective["seed"] == SEEDS[mode[-1]]
                        and objective["limits"]["calls"] == 5, "unmatched job")
                for field in ("installation", "limits"):
                    require(shared.setdefault(field, objective[field]) == objective[field],
                            "different equipment or budget")
                row["experiments"] = trace(*receipts(root, mode, key))
                row["observation_calls"] = sum(c["node"] == "intervene" for c in row["calls"])
                row["repair_calls"] = sum(c["node"] == "retry" for c in row["calls"])
                row["first_public"] = row["trials"][0]["public"] if row["trials"] else None
                row["final_public"] = (row["trials"][row["selected"]-1]["public"]
                                       if row["selected"] else None)
                orders[key]["arms"][mode] = row
                signatures[key, mode] = sig
    counts = {m: summarize([o["arms"][m] for o in orders.values()]) for m in MODES}
    combined = {style: delivery(orders, style) for style in ("unit", "witness")}
    overall = summarize([r for o in orders.values() for r in o["arms"].values()])
    comparisons = {}
    for suffix, seed in SEEDS.items():
        a, b = "baseunit"+suffix, "basewitness"+suffix
        comparisons[str(seed)] = paired(orders, signatures, counts, a, b)
        for key, order in orders.items():
            order["pairs"][str(seed)] = dict(first=compare([signatures[key, a], signatures[key, b]]))
    return dict(orders=orders, totals=counts, combined=combined, overall=overall,
                paired=comparisons, **shared)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]))))
