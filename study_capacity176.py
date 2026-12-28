"""Offline comparison after studio_evidence check, using only public sealed receipts.

First, any and final refer to independent grades. Final is the retained product.
Null means unavailable, including any when a lost trial could change the answer.
Wall and CPU cover production and verification. The exam is outside this meter.
Call inputs/outputs are observed tokens. Resource totals include reservations
charged on transport faults. Operations count Execute events, including starts
that did not return. Tools also include the final QA inspection when present.
"""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.work import content
from study_freedom import run
from study_outcome import receipts


MODELS = ("base", "mid", "large")
POLICIES = {"library": {"whole": "retrywhole", "unit": "isolateunit"},
            "design": {"free": "atelier", "trans": "translate"}}


def trials(order, material, calls, grades, stamps):
    book = material["attempts"] if material else []
    rows, selected = [], None
    if not book:
        # A later interruption can leave a graded first draft without a G3 book.
        require(not grades or grades.keys() == {"first"}, "unexpected partial grades")
        if grades:
            draft = next(c for c in calls if c["node"] == "draft" and c["state"] == "ok")
            text = content(draft["response"]["text"], order)
            require(digest(text.encode()) == grades["first"]["product"], "unbound first")
        return rows, selected
    require((not stamps or len(book) == len(stamps)) and len(grades) == len(book)+2, "trial coverage")
    for i, d in enumerate(book, 1):
        grade = grades[f"trial{i}"]
        require(d["number"] == i and d["base"] == selected and d["selected"] in (selected, i)
                and d["selected"] is not None and digest(d["text"].encode()) == grade["product"],
                "trial drift")
        selected = d["selected"]
        row = dict(step=i, calls=d["calls"], selected=selected, route=d["plan"]["route"],
                   public=d["screen"]["verdict"], passed=grade["passed"])
        if "trace" in d:
            conditions = d["trace"]["conditions"]
            row.update(target=d["plan"]["target"], public_cases=len(conditions),
                       public_passed=len(d["trace"]["passed"]),
                       unobserved=sum(c["result"] == "unobserved" for c in conditions))
        rows.append(row)
    require(grades["trial1"] == grades["first"] and grades[f"trial{selected}"] == grades["current"]
            and material["first"] == book[0]["text"] and material["current"] == book[selected-1]["text"],
            "retained grade drift")
    return rows, selected


def measure(root, archive, cohort, mode, key, record):
    cost, _, attachment = run(archive, cohort, mode, key, record)
    meter = decode(archive.read(key+".json"))
    objective = decode(archive.read(key+"/runs/job/objective.json"))
    order, material, calls = receipts(root, mode, key)
    require(attachment == digest(archive.read(key+"/input.json")), "order drift")
    grades = record["grades"]
    stamps = meter.get("trial_ns", [])
    require(all(type(t) is int and 0 < t <= meter["production_ns"] for t in stamps)
            and stamps == sorted(set(stamps)) and len(stamps) == cost["operations"].count("check")
            and (not stamps or len(stamps) == record["usage"]["repairs"]+1),
            "incomplete or inconsistent trial times")
    history, selected = trials(order, material, calls, grades, stamps)
    log = []
    for i, c in enumerate(calls):
        r = c.get("response", {})
        require(c["number"] == i+1 and c["device"] == objective["installation"]["id"]
                and c["seed"] == objective["seed"]+i and
                (not r or r["seed"] == c["seed"]), "call drift")
        log.append(dict(node=c["node"], state=c["state"], seed=c["seed"], maximum=c.get("maximum"),
                        input=r.get("input"), output=r.get("output"), truncated=r.get("limit")))
    # The first draft can be retried after a transport fault. Compare the
    # actual generation that supplied it, preserving all calls in the log.
    first = next((c for c in calls if c["node"] == "draft" and c["state"] == "ok"),
                 calls[0] if calls else {})
    response = first.get("response", {})
    product = grades.get("first", {}).get("product")
    signature = dict(message=version(first["message"]) if first else None,
                     seed=first.get("seed"), maximum=first.get("maximum"),
                     prompt=response.get("prompt"), output=response.get("text"), product=product)
    # Only the first grade can survive without the book. Count later missing
    # trials from the production timestamps, never as failed candidates.
    recovered = not history and product is not None
    missing = max(0, len(stamps) - len(history) - int(recovered))
    ever = any(g["passed"] for g in grades.values())
    if not ever and (missing or not grades):
        ever = None
    usage = record["usage"]
    resources = {k: usage[k] for k in ("calls", "tools", "input_tokens", "output_tokens",
                                      "repairs", "reused", "recoveries")}
    resources.update(tokens=usage["input_tokens"]+usage["output_tokens"],
                     truncations=len(cost["capped"]), operations=len(cost["operations"]),
                     wall_ns=meter["elapsed_ns"], cpu_ns=meter["cpu_ns"],
                     production_ns=meter["production_ns"], verification_ns=meter["verification_ns"])
    row = dict(sequence=meter["sequence"], first=cost["first"], any=ever, final=cost["current"],
               delivered=cost["delivered"], status=cost["status"], reason=cost["terminal"],
               stop=(material or {}).get("stop"), selected=selected, trials=history,
               recovered_first=recovered, ungraded_trials=missing,
               calls=log, operations=Counter(cost["operations"]), resources=resources)
    return row, signature, attachment, order["kind"], objective


def compare(signatures):
    def same(field):
        values = [s[field] for s in signatures]
        return None if None in values else len(set(values)) == 1

    return {"same_"+field: same(field) for field in signatures[0]}


def totals(rows):
    result = dict(n=len(rows), resources=Counter(), operations=Counter())
    for field in ("first", "any", "final", "delivered"):
        result[field] = sum(row[field] is True for row in rows)
        if field != "delivered":
            result["missing_"+field] = sum(row[field] is None for row in rows)
    for field in ("recovered_first", "ungraded_trials"):
        result[field] = sum(row[field] for row in rows)
    for row in rows:
        result["resources"].update(row["resources"])
        result["operations"].update(row["operations"])
    return result


def report(root):
    campaign = decode(read(root/"campaign.json"))
    results = decode(read(root/"results.json"))
    modes, arms = campaign["modes"], results["arms"]
    require(len(modes) == 6 and set(modes) == arms.keys() == results["archives"].keys(), "arm coverage")
    kind, = (kind for kind, suffixes in POLICIES.items()
             if {m+s for m in MODELS for s in suffixes} == set(modes))
    policies = POLICIES[kind]
    keys = sorted(arms[modes[0]])
    require(len(keys) == 2, "order count")
    models, limits, counts, inputs, signatures = {}, {}, {}, {}, {}
    orders = {key: dict(arms={}) for key in keys}
    for mode in modes:
        model, = (m for m in MODELS if mode.startswith(m))
        path = root/(mode+".zip")
        require(digest(read(path)) == results["archives"][mode] and arms[mode].keys() == orders.keys(),
                "archive or order coverage")
        with ZipFile(path) as archive:
            for key in keys:
                row, sig, pin, task, objective = measure(
                    root, archive, campaign["cohort"], mode, key, arms[mode][key])
                require(task == kind and pin == inputs.setdefault(key, pin), "unmatched order")
                profile, caps = objective["installation"], objective["limits"]
                require(profile == models.setdefault(model, profile)
                        and caps == limits.setdefault(mode, caps), "installation drift")
                orders[key]["arms"][mode] = row
                signatures[key, mode] = sig
        counts[mode] = totals([orders[key]["arms"][mode] for key in keys])
    require(len({p["model_sha256"] for p in models.values()}) == len(MODELS), "duplicate models")
    for key, order in orders.items():
        order["first_across_modes"] = compare([signatures[key, m] for m in modes])
        order["first_within_model"] = {
            m: compare([signatures[key, m+s] for s in policies]) for m in MODELS}
    runs = [row for order in orders.values() for row in order["arms"].values()]
    overall = totals(runs)
    # Sum the integer meter readings before conversion.
    for row in [*runs, *counts.values(), overall]:
        resources = row["resources"]
        for name in ("wall", "cpu", "production", "verification"):
            resources[name+"_seconds"] = resources.pop(name+"_ns") / 10**9
    require(len({version(v) for v in limits.values()}) == 1, "unequal budgets")
    return dict(kind=kind, policies=policies, models=models, limits=limits,
                orders=orders, totals=counts, overall=overall)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]))))
