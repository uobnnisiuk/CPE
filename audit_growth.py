"""Cross-cohort audit after audit_e24.py and qualify_e24.py. No grading inputs or activation."""
import argparse
from collections import Counter

from audit_e24 import CONTROLLERS, GRADERS, PROFILE, ROOT
from bench_e24 import APPROVED, INSTALLATIONS, ORDERS
from cpe import stock
from cpe.plant import decode, digest, encode, read, require, save_new, version


def acquire(era, groups, parent):
    """Link each installed entry back to an accepted order and its own QA."""
    folder = ROOT/f"records/e{era}/acquisition"
    book, proposal, review, cost = (decode(read(folder/(k+".json")))
                                    for k in ("edition", "proposal", "review", "cost"))
    additions = review["qualified"]
    require(version(book) == APPROVED[era-24] and version(review) == book["review"]
            and version(proposal) == review["proposal"] and proposal["parent"] == book["parent"]
            and stock.edition(parent, additions, version(review)) == book, "edition chain")
    require(cost["inference_calls"] == 0 and all(type(cost[k]) is int and cost[k] > 0
            for k in ("acquisition_ns", "replay_and_scoring_ns")), "acquisition meter")
    require(all(version(o) == k for k, o in proposal["origins"].items())
            and all(version(o) == k for k, o in review["observations"].items()), "evidence keys")
    origins = {}
    for key, item in additions.items():
        source = proposal["origins"][item["origin"]]
        proof = review["observations"][item["evidence"]]
        task, field = source["run"], source["field"]
        mode = ("menu" if groups["menu"]["runs"][task]["accepted"] else "replan") if era == 24 else "reuse"
        group = groups[mode]
        run = group["runs"][task]
        path = ROOT/f"examples/e{era}/{task}.json"
        api = decode(read(path))["interface"]
        parents = {k for b in run.get("bindings", {}).values() for k in b["ids"]}
        require(run["accepted"] and run["calls"] and field not in run.get("bindings", {})
                and (era == 24 or run["mixed"]) and item["epoch"] == era-23
                and sorted(parents) == source["parents"] == item["parents"]
                and source["order"] == digest(read(path)) and source["external"] == group["grading"]
                and source["active"] == run["revisions"][-1]["ref"] and source["product"] == run["delivery"]
                and all(source[k] == run[k] for k in ("manifest", "approval")), "origin run")
        term = stock.portable(api, run["terms"][field])
        require(term == item["term"] and key == stock.identity(term)
                and dict(id=key, origin=item["origin"], term=term) in proposal["candidates"]
                and proof["field"] == field and proof["term"] == version(term)
                and proof["api"] == version(api) and proof["verdict"] == "Pass"
                and proof["checked"] == 17, "origin field")
        origins[key] = f"e{era}/{task}"
    summary = dict(stock=version(book), added=len(origins), inventory=len(book["entries"]),
                   source_orders=sorted(set(origins.values())), cost=cost)
    return book, origins, summary


def contributions(era, mode, runs, book, origins):
    """Count accepted fields once. A composed field has two operand references."""
    counts = Counter()
    sources = {}
    for task, row in runs.items():
        api = decode(read(ROOT/f"examples/e{era}/{task}.json"))["interface"]
        fields = api["fields"].keys()
        bindings = row["bindings"]
        require(bindings.keys() <= fields and row["bound"] == len(bindings), "binding coverage")
        used, direct, references = set(), Counter(), Counter()
        for name, binding in bindings.items():
            ids, op = binding["ids"], binding["op"]
            require((op == "direct" and len(ids) == 1) or
                    (mode == "compose" and op in ("plus", "minus") and len(ids) == len(set(ids)) == 2),
                    "recipe arity or route")
            terms = [book["entries"][k]["term"] for k in ids]
            term = terms[0] if op == "direct" else op+"("+",".join(terms)+")"
            require(not set(ids) & book["withdrawn"].keys() and stock.portable(api, binding["term"]) == term
                    and (not row["terms"] or row["terms"][name] == binding["term"]), "wrong recipe")
            for key in ids:
                origin = origins[key]
                used.add(origin)
                source_era = origin.split("/")[0]
                references["operands_"+source_era] += 1
                if op == "direct":
                    direct["direct_"+source_era] += 1
        derived = len(bindings)-sum(direct.values())
        require(derived == row["derived"], "derived fields")
        if not row["accepted"]:
            continue
        require(row["terms"].keys() == fields and bool(fields-bindings.keys()) == bool(row["calls"]),
                "residual design")
        sources[task] = sorted(used)
        counts.update(direct)
        counts.update(references)
        counts.update(fields=len(fields), bound=len(bindings), residual=len(fields-bindings.keys()),
                      derived=derived, composed_orders=int(derived > 0),
                      deterministic=int(not row["calls"]),
                      deterministic_multi_origin=int(not row["calls"] and len(used) > 1),
                      mixed=int(bool(bindings and row["calls"])))
    for k in ("bound", "residual", "derived", "composed_orders", "deterministic",
              "deterministic_multi_origin", "mixed", "direct_e24", "direct_e25", "operands_e24", "operands_e25"):
        counts.setdefault(k, 0)
    return dict(counts, source_orders=sources)


def measure(era, mode, group):
    rows, total = group["runs"], group["total"]
    require(rows.keys() == set(ORDERS[era].split()) and total["n"] == len(rows)
            and group["controller"] == CONTROLLERS[era][mode], "cohort")
    for row in rows.values():
        require(row["elapsed_ns"] == row["control_ns"]+row["inference_ns"]+row["test_ns"] > 0
                and row["unsuccessful_ns"] == (0 if row["accepted"] else row["elapsed_ns"])
                and row["accepted"] == (row["delivered"] and row["public"] == row["private"] == "Pass")
                and row["escapes"] == (row["delivered"] and "Fail" in (row["public"], row["private"]))
                and (not row["delivered"] or row["qa_checked"] == 17), "cost or verdict")
    sums = {}
    for k in ("accepted", "escapes", "inconclusive", "calls", "input_tokens", "output_tokens", "tools",
              "elapsed_ns", "control_ns", "inference_ns", "test_ns", "unsuccessful_ns", "grading_ns"):
        value = sum(r[k] for r in rows.values())
        actual = total[k[:-3]+"_s"] == value/1e9 if k.endswith("_ns") else total[k] == value
        require(actual, "cost total "+k)
        sums[k] = value
    speed = 3600*sums["accepted"]/(sums["elapsed_ns"]/1e9)
    require(total["good_per_hour"] == speed and total["tokens"] == sums["input_tokens"]+sums["output_tokens"],
            "throughput")
    return dict(sums, orders=len(rows), good_per_hour=speed, startup_s=total["startup_s"],
                install_ns=total.get("install_ns"), tokens=total["tokens"])


def compare(metrics, mode, control, **extra):
    a, b = metrics[mode], metrics[control]
    # Exact comparison, including time spent on failures. Setup and grading are separate.
    tests = dict(accepted_maintained=a["accepted"] >= b["accepted"], no_escapes=a["escapes"] == 0,
                 faster=a["accepted"]*b["elapsed_ns"] > b["accepted"]*a["elapsed_ns"], **extra)
    return dict(control=control, tests=tests, quantitative_pass=all(tests.values()),
                delta={k: a[k]-b[k] for k in ("accepted", "elapsed_ns", "calls", "tokens")})


def growth():
    stages, books, origins = {}, {}, {}
    for era in (24, 25, 26):
        raw = read(ROOT/f"records/e{era}/results.json")
        report = decode(raw)
        groups = report["groups"]
        require(report["model"] == PROFILE and report["grader"] == GRADERS[era]
                and groups.keys() == CONTROLLERS[era].keys(), "experiment binding")
        metrics = {mode: measure(era, mode, group) for mode, group in groups.items()}
        accepted = {}
        for mode, group in groups.items():
            index = INSTALLATIONS.get((era, mode))
            if index:
                require(group["total"]["stock"] == APPROVED[index-1], "installation")
                accepted[mode] = contributions(era, mode, group["runs"], books[index], origins)
        stage = dict(results=digest(raw), metrics=metrics, accepted_transfer=accepted)
        stages[f"e{era}"] = stage
        if era < 26:
            book, added, capture = acquire(era, groups, books.get(1))
            books[era-23] = book
            origins.update(added)
            stage["acquisition"] = capture
        if era == 24:
            tests = dict(multiple_sources=len(capture["source_orders"]) >= 2, qualified=capture["added"] >= 6)
            stage["admission"] = dict(tests=tests, quantitative_pass=all(tests.values()))
        if era == 25:
            reuse = accepted["reuse"]
            stage["reuse"] = compare(metrics, "reuse", "menu",
                deterministic_recombination=reuse["deterministic_multi_origin"] >= 2,
                mixed_success=reuse["mixed"] >= 1)
        if era == 26:
            stage["first"] = compare(metrics, "first", "menu")
            stage["second"] = compare(metrics, "second", "first",
                new_deterministic=accepted["second"]["deterministic"] > accepted["first"]["deterministic"])
            stage["compose"] = compare(metrics, "compose", "second",
                composed_success=accepted["compose"]["composed_orders"] > 0,
                fewer_calls_or_more_goods=metrics["compose"]["calls"] < metrics["second"]["calls"]
                or metrics["compose"]["accepted"] > metrics["second"]["accepted"])
            stage["vs_menu"] = {mode: compare(metrics, mode, "menu") for mode in ("second", "compose")}
    return dict(contract="growth/1", stages=stages, pending="Separate safety, regression and adoption review")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    target = ROOT/"records/e26/growth.json"
    data = encode(growth())
    if parser.parse_args().write:
        save_new(target, data)
    require(read(target) == data, "growth evidence changed")
    print("Verified public costs, qualified origins and quantitative criteria.")
