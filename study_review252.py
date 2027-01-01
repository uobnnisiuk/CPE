"""Summarize published E225–251 delivery records. No inference or regrading."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from study_writing248 import analysis, packets


# Only campaigns with first-use orders. The failed first run in E249 is not
# in its final campaign. Its restarted q1 remains a retest (e249-protocol.md).
CAMPAIGNS = (226, 228, 230, 232, 234, 236, 238, 239, 241, 243, 245, 247, 249, 251)
RETEST = "e249/q1"
SEEDS = {"a": 71, "b": 83}


def check(condition, where):
    if not condition:
        raise ValueError(f"record mismatch at {where}")


def design_reading():
    """Compare the exact E130 delivery with E248's later, non-binding reading."""
    old, later = Path("records/e130"), Path("records/e248")
    record = json.loads((old / "results.json").read_bytes())["arms"]["purpose"]["n3"]
    final = record["grades"]["current"]
    product = (old / "products/purpose/n3/runs/dispatch" / record["file"]).read_bytes()
    check(final["passed"] and sha256(product).hexdigest() == final["product"], old)
    trials = json.loads((later / "writing.json").read_bytes())
    plain = trials["jobs"]["e130-n3"]["rows"]["plain"]["record"]["product"]
    check(plain.encode() == product, "e130/n3")
    readings = analysis(later, *packets(trials))
    check(readings == json.loads((later / "readings.json").read_bytes()), later)
    return {"product": final["product"], "e130_votes": final["votes"],
            "e248_reading": readings["items"]["e130-n3"]["plain"]}


def audit():
    seen, orders = set(), {}
    failed, rejected = set(), set()
    stops = Counter(runs_with_passing_trial=0)
    cost = {key: Counter() for key in ("unit", "alone", "all")}
    for release in CAMPAIGNS:
        era = f"e{release}"
        records = Path("records") / era
        manifest = (Path("examples") / era / "manifest.json").read_bytes()
        cohort = json.loads(manifest)
        campaign = json.loads((records / "campaign.json").read_bytes())
        arms = json.loads((records / "results.json").read_bytes())["arms"]
        check(sha256(manifest).hexdigest() == campaign["cohort"], era)
        check(campaign["modes"] == cohort["modes"] and
              sorted(campaign["modes"]) == sorted(arms), era)
        modes = {arm[4:-1] for arm in arms}
        check({"unit", "alone"} <= modes and
              set(arms) == {f"base{m}{s}" for m in modes for s in SEEDS}, era)
        keys = [order["key"] for order in cohort["orders"]]
        check(all(sorted(runs) == sorted(keys) for runs in arms.values()), era)
        for order in cohort["orders"]:
            key = order["key"]
            name = f"{era}/{key}"
            raw = (Path("examples") / era / f"{key}.json").read_bytes()
            source = json.loads(raw)
            check(source["kind"] == "library" and len(source["api"]) == 2 and
                  sum(len(spec["tests"]) for spec in source["api"]) == 8, name)
            digest = sha256(raw).hexdigest()
            check(digest == order["sha256"] and digest not in seen, name)
            seen.add(digest)
            shipped = orders[name] = {}
            for suffix, seed in SEEDS.items():
                first = arms[f"baseunit{suffix}"][key]["grades"]["first"]
                check(first == arms[f"basealone{suffix}"][key]["grades"]["first"], name)
                if first["passed"]:
                    shipped.setdefault("direct", []).append(seed)
                for mode in sorted(modes):
                    arm = f"base{mode}{suffix}"
                    run = arms[arm][key]
                    usage, final = run["usage"], run["grades"]["current"]
                    check(bool(run["file"]) == final["passed"], (name, arm))
                    if run["file"]:
                        product = records / "products" / arm / key / "runs/dispatch" / run["file"]
                        check(sha256(product.read_bytes()).hexdigest() == final["product"], product)
                        shipped.setdefault(mode, []).append(seed)
                    if mode in ("unit", "alone"):
                        check(first["passed"] == (final["passed"] and usage["calls"] == 1), (name, arm))
                        if first["passed"]:
                            check(first["product"] == final["product"], (name, arm))
                    if name == RETEST:
                        continue
                    counts = {k: usage[k] for k in ("calls", "input_tokens", "output_tokens", "tools")}
                    counts.update(runs=1, elapsed_ns=run["elapsed_ns"], cpu_ns=run["cpu_ns"])
                    cost["all"].update(counts)
                    if mode in ("unit", "alone"):
                        cost[mode].update(counts)
                    if not run["file"]:
                        grades = run["grades"]
                        trials = [v for k, v in grades.items() if k.startswith("trial")]
                        check(grades["first"] in trials and final in trials, (name, arm))
                        failed.update((name, g["product"]) for g in trials)
                        stops[usage["status"]] += 1
                        stops["trials"] += len(trials)
                        stops["runs_with_passing_trial"] += any(g["passed"] for g in trials)
                        if usage["status"] == "Review":
                            rejected.add((name, final["product"]))

    retest = orders.pop(RETEST)
    stops.update(distinct_order_products=len(failed), distinct_review_rejections=len(rejected))

    def summarize(modes):
        hits = {name: sorted({s for m in modes for s in row.get(m, ())})
                for name, row in orders.items()}
        return {"orders": sum(bool(x) for x in hits.values()),
                "starts": sum(map(len, hits.values())),
                "both_starts": sum(len(x) == 2 for x in hits.values())}

    return {"first_use_orders": len(orders), "retest": {RETEST: retest},
            "delivery_starts": orders, "resources": cost, "undelivered": stops,
            "known_design": design_reading(),
            "coverage": {"direct": summarize(["direct"]), "unit": summarize(["unit"]),
                         "alone": summarize(["alone"]), "union": summarize(["unit", "alone"]),
                         "all": summarize(set().union(*orders.values()) - {"direct"})}}


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True, indent=2))
