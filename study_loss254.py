"""Post-seal only. Compare G3, issued work and deliveries without executing submissions."""
from collections import Counter, defaultdict
import json
from pathlib import Path
from zipfile import ZipFile

from cpe.plant import digest, version
from cpe.studio.lineage import Lineage
from study_review252 import CAMPAIGNS, RETEST, SEEDS, audit, check

REACH = ("unseen", "type", "other", "value", "public")


def stage(d):
    results = [x["result"] for x in d["trace"]["conditions"]]
    check(len(results) == 8 and results.count("unobserved") == 8 - d["screen"]["checked"], "coverage")
    if "unobserved" in results:
        check(results.count("unobserved") == 8, "partial report")
        return "unseen"
    if any(r.endswith(" raised=TypeError") for r in results):
        return "type"
    if any(" raised=" in r for r in results):
        return "other"
    check(all(r == "passed" or " actual=" in r for r in results), "unexpected result")
    return "public" if results.count("passed") == 8 else "value"


def read_run(z, key, r, seed):
    path = key + "/runs/job/"
    g3 = json.loads(z.read(path + "g3.json"))["material"]
    Lineage(**g3["trial_graph"]).check()
    calls = [e["details"] for e in map(json.loads, z.read(path + "events.jsonl").splitlines())
             if e["event"] == "Inference"]
    drafts = g3["attempts"]
    check(len(calls) == r["usage"]["calls"] <= 5, "calls")
    for i, d in enumerate(drafts, 1):
        grade = r["grades"][f"trial{i}"]
        check(i == d["number"] and 1 <= d["calls"] <= len(calls)
              and digest(d["text"].encode()) == grade["product"], "trial")
        observed = d["trace"]["conditions"]
        check({x["id"] for x in observed if x["result"] == "passed"} == set(d["trace"]["passed"]),
              "public hits")
    final = drafts[drafts[-1]["selected"] - 1]
    check(g3["current"] == final["text"] and
          digest(final["text"].encode()) == r["grades"]["current"]["product"], "selection")
    slots = []
    for i, c in enumerate(calls, 1):
        check(c["seed"] == seed+i-1, "seed")
        issued = {k: c[k] for k in ("device", "operation", "maximum", "seed", "message")}
        work = ("piece" if c["node"] == "piece" else
                "local" if c["message"].get("start", "").startswith("def ") else "whole")
        products = [(d["text"], d["screen"], d["selected"]) for d in drafts if d["calls"] == i]
        slots.append((work, version(issued), version(c["response"]), version(products)))
    return dict(shipped=bool(r["file"]), slots=slots, drafts=drafts, final=final,
                tokens=r["usage"]["input_tokens"] + r["usage"]["output_tokens"])


def difference(a, b):
    # Do not splice responses after the first difference.
    for i, (x, y) in enumerate(zip(a, b), 1):
        if x[1] != y[1]:
            return i, x[0] + "_to_" + y[0]
        check(x[2] == y[2], "different reply to identical request")
        if x[3] != y[3]:
            return i, "products"
    check(len(a) == len(b), "unequal stop")
    return 0, "same"


def study():
    historical = json.loads(Path("records/e252/review.json").read_bytes())
    check(audit() == historical, "E252")
    runs = defaultdict(dict)
    for n in CAMPAIGNS:
        root = Path(f"records/e{n}")
        results = json.loads((root / "results.json").read_bytes())
        for arm, jobs in results["arms"].items():
            path = root / (arm + ".zip")
            check(digest(path.read_bytes()) == results["archives"][arm], path)
            with ZipFile(path) as z:
                for key, r in jobs.items():
                    name = f"e{n}/{key}"
                    if name == RETEST:
                        continue
                    check(json.loads(z.read(key+"/input.json")) ==
                          json.loads(Path(f"examples/{name}.json").read_bytes()), name)
                    seed = SEEDS[arm[-1]]
                    runs[name, seed][arm[4:-1]] = read_run(z, key, r, seed)

    cases = defaultdict(list)
    stages = defaultdict(Counter)
    repeats = Counter()
    counts, changes = defaultdict(Counter), []
    for (name, seed), group in sorted(runs.items()):
        cases[name].extend(group.values())
        stages["common_first"][stage(group["unit"]["drafts"][0])] += 1
        for a in group.values():
            if a["shipped"]:
                continue
            stages["last"][stage(a["final"])] += 1
            stages["first"][stage(a["drafts"][0])] += 1
            stages["proposals"].update(map(stage, a["drafts"]))
            stages["unseen_verdict"].update(d["screen"]["verdict"] for d in a["drafts"]
                                            if stage(d) == "unseen")
            values = [d for d in a["drafts"] if stage(d) == "value"]
            reports = {version(d["trace"]["conditions"]) for d in values}
            repeats.update(runs=bool(values), repeated_runs=len(reports) < len(values),
                           texts=len({d["text"] for d in values}), reports=len(reports))

        # Before and including E234 the comparison is to unit. Later, to reclaim.
        base = "unit" if name[:4] <= "e234" else "reclaim"
        pairs = [("controls", "alone", "unit")]
        pairs.extend(("other", base, k) for k in group if k not in ("alone", "unit", base))
        for kind, left, right in pairs:
            a, b = group[left], group[right]
            slot, action = difference(a["slots"], b["slots"])
            if kind == "controls":
                check(slot != 1, "first draft")
            fate = ("both" if b["shipped"] else "left") if a["shipped"] else (
                "right" if b["shipped"] else "neither")
            counts[kind][action + "/" + fate] += 1
            if fate in ("left", "right"):
                winner, missed = (a, b) if a["shipped"] else (b, a)
                end = winner["final"]["calls"]
                passed = winner["slots"][end-1]
                other = missed["slots"][end-1] if len(missed["slots"]) >= end else None
                changes.append(dict(order=name, seed=seed, left=left, right=right, slot=slot,
                                    first_change=action, delivered=left if a["shipped"] else right,
                                    delivered_slot=end, work=passed[0],
                                    alternative=other[0] if other else "stopped",
                                    same_request=other[1] == passed[1] if other else None,
                                    calls=[len(a["slots"]), len(b["slots"])]))

    orders, totals = {}, defaultdict(Counter)
    for name, rows in cases.items():
        if any(a["shipped"] for a in rows):
            continue
        drafts = [d for a in rows for d in a["drafts"]]
        reach = max(map(stage, drafts), key=REACH.index)
        hits = [set().union(*(d["trace"]["passed"] for d in a["drafts"])) for a in rows]
        full = set()
        for d in drafts:
            conditions = d["trace"]["conditions"]
            full.update({x["name"] for x in conditions} -
                        {x["name"] for x in conditions if x["result"] != "passed"})
        cost = dict(runs=len(rows), calls=sum(len(a["slots"]) for a in rows),
                    tokens=sum(a["tokens"] for a in rows), trials=len(drafts))
        totals[reach].update(cost, orders=1)
        orders[name] = dict(cost, reach=reach, full_functions=sorted(full),
                            best_run_union=max(map(len, hits)), across_runs=len(set.union(*hits)),
                            stages=Counter(map(stage, drafts)))
    check(sum(stages["proposals"].values()) == historical["undelivered"]["trials"], "coverage")
    return dict(undelivered_orders=orders, totals=totals, stages=stages, value_repeats=repeats,
                paired=counts, different_delivery=changes)


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, sort_keys=True))
