"""IMP fits, L3 applies. Paired outcomes are never available during production."""
import re

from .plant import require, version

GRID = tuple(range(0, 101, 5))


def observe(trials, features):
    """Aggregate by candidate, without source material, answer keys or case identifiers."""
    rows = list(trials)
    require(rows and len({(run, slot) for run, slot, *_ in rows}) == len(rows), "unpaired experience")
    for run, slot, signals, inexpensive, baseline in rows:
        require(type(inexpensive) is bool and type(baseline) is bool and
                all(type(signals[k]) is int for k in features), "missing observation")
    result = []
    for name in features:
        for lower in GRID:
            eligible = [row for row in rows if row[2][name] >= lower]
            result.append(dict(feature=name, minimum=lower, count=len(eligible),
                               orders=len({row[0] for row in eligible}),
                               hits=sum(row[3] for row in eligible), baseline=sum(row[4] for row in eligible)))
    return result


def propose(scope, features, evidence, sources, minimum=3):
    """No deployment rights. Require support across independent orders, no observed errors."""
    require(type(minimum) is int and minimum >= 3, "insufficient support")
    require([(r["feature"], r["minimum"]) for r in evidence] ==
            [(f, k) for f in features for k in GRID], "incomplete exploration")
    eligible = []
    for row in evidence:
        require(0 <= row["orders"] <= row["count"] and
                all(0 <= row[k] <= row["count"] for k in ("hits", "baseline")), "invalid outcomes")
        if row["orders"] >= minimum and row["hits"] == row["count"]:
            eligible.append(row)
    best = max(eligible, key=lambda r: (r["count"], -features.index(r["feature"]), r["minimum"]),
               default=None)
    return dict(contract=1, scope=scope, support=best, evidence=version(evidence), sources=sources)


def assign(policy, scope, features, rows, cheap, default):
    require(type(policy) is dict and set(policy) == {"contract", "scope", "support", "evidence", "sources"}
            and version(policy["contract"]) == version(1) and policy["scope"] == scope
            and type(policy["sources"]) is list and 0 < len(policy["sources"]) <= 128
            and all(type(v) is str and re.fullmatch("[0-9a-f]{64}", v)
                    for v in [policy["evidence"], *policy["sources"]])
            and len(set(policy["sources"])) == len(policy["sources"]), "incompatible method")
    rule = policy["support"]
    if rule is None:
        return [default]*len(rows)
    require(type(rule) is dict and set(rule) == {"feature", "minimum", "orders", "count", "hits", "baseline"}
            and rule["feature"] in features and all(type(rule[k]) is int for k in rule if k != "feature")
            and rule["minimum"] in GRID and rule["count"] == rule["hits"] >= rule["orders"] >= 3
            and 0 <= rule["baseline"] <= rule["count"], "unsupported policy")
    return [cheap if item[rule["feature"]] >= rule["minimum"] else default for item in rows]


def strata(trials, features):
    """Partition on repeated, pre-action tags. One trial has equal weight in each matched stratum."""
    groups = {"*": []}
    for row, tags in trials:
        require("*" not in tags, "reserved stratum")
        groups["*"].append(row)
        for tag in set(tags):
            groups.setdefault(tag, []).append(row)
    return {tag: observe(group, features) for tag, group in sorted(groups.items())
            if len({r[0] for r in group}) >= 3}


def combine(scope, features, evidence, sources):
    """Publish only support and matched guards, never order keys or the cases themselves."""
    selected = {key: propose(scope, features, rows, sources)["support"] for key, rows in evidence.items()}
    return dict(contract=2, scope=scope, evidence=version(evidence), sources=sources,
                rules={key: rule for key, rule in selected.items() if rule is not None})


def delegate(policy, scope, features, rows, tags, cheap, default):
    require(type(policy) is dict and set(policy) == {"contract", "scope", "evidence", "sources", "rules"}
            and version(policy["contract"]) == version(2) and policy["scope"] == scope
            and type(policy["rules"]) is dict and len(policy["rules"]) <= 128
            and len(rows) == len(tags), "conditional method")
    base = dict(policy)
    rules = base.pop("rules")
    base.update(contract=1, support=None)
    decisions = assign(base, scope, features, rows, cheap, default)
    for key, rule in rules.items():
        require(type(key) is str and 0 < len(key) <= 40 and rule is not None, "invalid stratum")
        options = assign(dict(base, support=rule), scope, features, rows, cheap, default)
        for i, choice in enumerate(options):
            if choice == cheap and (key == "*" or key in tags[i]):
                decisions[i] = choice
    return decisions


# Global minimum and/or repeated-context minimum. Zero disables a family.
CONFIGURATIONS = ((0, 0), (3, 0), (3, 3), (4, 4), (0, 3), (0, 4))


def eligible(scope, features, evidence, sources, support):
    rules = combine(scope, features, evidence, sources)
    for key in list(rules["rules"]):
        lower = support[0 if key == "*" else 1]
        if lower:
            revised = propose(scope, features, evidence[key], sources, minimum=lower)["support"]
            if revised:
                rules["rules"][key] = revised
                continue
        del rules["rules"][key]
    return rules


def compete(scope, features, pairs, sources):
    """Measure hypothetical delegation on unseen orders, never mix a sibling slot into training."""
    pairs = list(pairs)
    runs = list(dict.fromkeys(row[0] for row, _ in pairs))
    require(len(runs) >= 5, "insufficient order history")
    scores = [dict(minima=list(cfg), correct=0, incorrect=0, affected_orders=0) for cfg in CONFIGURATIONS]
    for held in runs:
        train = [p for p in pairs if p[0][0] != held]
        test = [p for p in pairs if p[0][0] == held]
        evidence = strata(train, features)
        for score in scores:
            candidate = eligible(scope, features, evidence, sources, score["minima"])
            mask = delegate(candidate, scope, features, [r[2] for r, _ in test], [t for _, t in test], True, False)
            score["affected_orders"] += any(mask)
            for ((_, _, _, good, _), _), active in zip(test, mask, strict=True):
                if active:
                    score["correct" if good else "incorrect"] += 1
    for row in scores:
        row["utility"] = row["correct"] - 5*row["incorrect"]
    return scores


def select(scores):
    require([tuple(r["minima"]) for r in scores] == list(CONFIGURATIONS), "incomplete trials")
    require(all(all(type(r[k]) is int and r[k] >= 0 for k in ("correct", "incorrect", "affected_orders"))
                and r["utility"] == r["correct"]-5*r["incorrect"] for r in scores), "invalid trials")
    return max(scores, key=lambda r: (r["utility"], -r["incorrect"]))["minima"]
