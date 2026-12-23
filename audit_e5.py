"""Offline E5 trial audit. Never import a candidate or read a private test."""
import argparse
from collections import Counter
from pathlib import Path
import json
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from audit_e4 import check, h, ledgers, v
from compare_e5 import orders
from cpe.generative import quality, software, workflow
from cpe.generative.equipment import diagnose, LIMITS
from cpe.generative.llama import Local, PROFILE
from cpe.plant import encode
from direct_e5 import checkpoints, MODES

ROOT = Path("records/e5")
GROUPS = ("direct", "known/e4", "known/e5", "final/e4", "final/e5")


def retain(path, items, write):
    if write:
        with ZipFile(path, "x") as z:
            for key, b in sorted(items.items()):
                z.writestr(ZipInfo(key), b, compress_type=ZIP_DEFLATED)
    else:
        with ZipFile(path) as z:
            check(len(items) == len(z.namelist()) and
                  {k: z.read(k) for k in z.namelist()} == items, "archive mismatch")


def equal_file(path, b, write):
    if write:
        with path.open("xb") as stream:
            stream.write(b)
    else:
        check(path.read_bytes() == b, "data drift "+str(path))


def load(path, out, write):
    if not write:
        return ledgers(path)
    out.mkdir(parents=True)
    for key in ("settings.json", "scores.json", "timing.jsonl"):
        if (path/key).exists():
            equal_file(out/key, (path/key).read_bytes(), True)
    runs = {r.name: {f.name: f.read_bytes() for f in r.iterdir()} for r in (path/"runs").iterdir()}
    retain(out/"ledgers.zip", {r+"/"+k: b for r, d in runs.items() for k, b in d.items()}, True)
    return runs


def accept(files, score, direct):
    manifest = files["manifest.json"]
    check(h(manifest) == score["manifest"] and
          json.loads(manifest) == {k: h(b) for k, b in files.items() if k != "manifest.json"}, "manifest")
    for first, filename in [(True, "initial.py" if direct else "first.py"),
                            (False, "revised.py" if direct else "delivery.zip")]:
        prefix = "first_" if first else ""
        verdicts = [score[prefix+k] for k in ("public", "private")]
        for k, verdict in zip(("public", "private"), verdicts):
            check(verdict in ({"Pass", "Fail", "Inconclusive"} if filename in files else {"NotRun"}),
                  "test state")
            if verdict == "Pass":
                check(score[prefix+k+"_checked"] > 0, "empty test")
        check(score["first" if first else "accepted"] == (verdicts == ["Pass", "Pass"]), "scores")
    check(score["inconclusive"] == ("Inconclusive" in score.values()), "inconclusive")
    if not direct:
        check(score["delivered"] == ("delivery.zip" in files) and score["false_accept"] ==
              (score["delivered"] and "Fail" in (score["public"], score["private"])), "escape")


def exposure(events, stats, spent, seed, *, profile=PROFILE):
    def details(kind):
        return [e["details"] for e in events if e["event"] == kind]
    usage, tests = details("Inference"), details("Tested")
    check(len(usage) == stats["calls"] <= LIMITS["calls"]-spent.get("calls", 0)
          and len(tests) == stats["tools"] <= LIMITS["tools"]-spent.get("tools", 0), "call caps")
    for i, u in enumerate(usage, spent.get("calls", 0)):
        check(u["seed"] == seed+i and u["device"] == profile["id"], "device identity")
        cap = 220 if u["node"] == "plan" else profile.get("service", {}).get("generation", 520)
        if u["state"] == "ok":
            reply = u["response"]
            check(reply["seed"] == u["seed"] and reply["input"] == u["count"] and
                  reply["prompt"] == v(Local().prompt(u["message"])) and
                  0 <= reply["output"] <= u["maximum"] <= cap
                  and u["count"]+u["maximum"] <= LIMITS["context"], "response")
    check(stats["inference_ns"] == sum(u["elapsed_ns"] for u in usage)
          and stats["test_ns"] == sum(t["elapsed_ns"] for t in tests)
          and stats["input_tokens"] == sum(u.get("count", 0) for u in usage)
          and stats["output_tokens"] == sum(u.get("response", {}).get("output", u.get("maximum", 0))
                                              for u in usage), "meter")
    output = stats["output_tokens"]+spent.get("output_tokens", 0)
    check(output <= LIMITS["output"] and output+stats["input_tokens"]+spent.get("input_tokens", 0)
          <= LIMITS["tokens"], "token caps")
    return usage, tests


def transition(node, strategy, before, after, call, test, identical):
    return dict(node=node, strategy=strategy, before=before, after=after,
                change=quality.change(before, after), identical=identical,
                input_tokens=call["count"], output_tokens=call["response"]["output"],
                inference_ns=call["elapsed_ns"], test_ns=test["elapsed_ns"],
                local_pass=not after["failures"])


def measure(functions, src, code):
    result = diagnose(src, functions)
    return software.observe(result, functions, code), result


def direct_trace(name, case, files, stats, usage, tests, revisions):
    path, request, f, initial, expected = case
    saved = json.loads(files["case.json"])
    mode = stats["mode"]
    check(saved == expected and files["initial.py"] == initial.encode()
          and name == mode+"-"+saved["original"], "different checkpoint")
    check(len(usage) == 1 and len(tests) == 1 and "delivery.zip" not in files, "one repair only")
    msg = usage[0]["message"]
    old = saved["test"]
    if mode == "e5":
        observation = software.observe(old, [f], initial)
        decision = quality.decide(observation, None, 1, 2, {})
        expected_msg = software.revision(request, f, "", observation, decision["action"], workflow.RULES)
        check(stats["strategy"] == decision["action"], "direct strategy")
    else:
        expected_msg = workflow.context(request, [f], "", saved["hint"] if mode == "e4" else "",
                                        dict(source=initial, errors=old["errors"][:4]), "bound-v2")
        if mode == "e4":
            check(v(msg) == saved["original_message"], "original prompt")
    check(msg == expected_msg, "checkpoint message")
    revised = workflow.extract(msg["start"]+usage[0]["response"]["text"], "")
    check(revised.encode() == files["revised.py"] and tests[0]["target"] == v(revised), "direct output")
    a, _ = measure([f], initial, initial)
    b, result = measure([f], revised, revised)
    check(result["verdict"] == tests[0]["result"]["verdict"] == stats["local"], "retest")
    revisions[name+"/1.py"] = initial.encode()
    revisions[name+"/2.py"] = revised.encode()
    return [transition(f["name"], stats["strategy"], a, b, usage[0], tests[0], initial == revised)]


def order_trace(name, mode, order, files, events, stats, tests, revisions):
    def obj(k):
        return json.loads(files[k+".json"])
    if "g2.json" not in files:
        check(not any(e["event"] == "Generated" for e in events)
              and {"first.py", "delivery.zip", "permit.json", "gate.json"}.isdisjoint(files),
              "unapproved work")
        return []
    a, b = obj("g1"), obj("g2")
    check(a["inputs"]["order"] == stats["attachment"] and a["functions"] == order["functions"]
          and b["normalization"] == "bound-v2" and b.get("quality_loop", "e4") == mode
          and b["g1"] == v(a) and a["parent"] == v(obj("objective")), "graph")
    specs = {f["name"]: f for f in order["functions"]}
    made, first, last, changes = {}, {}, {}, []
    command = None
    trials = Counter()
    for event in events:
        d, key = event["details"], event["event"]
        if key == "Repair":
            command = d
        if key == "Inference" and d["node"] != "plan" and d["state"] == "ok":
            call = d
        if key == "Generated":
            node = d["node"]
            trials[node] += 1
            check(node == call["node"] and d["trial"] == trials[node] <= b["steps"][node]["attempts"],
                  "trial binding")
            needed = set(specs[node]["uses"])
            for n in reversed(made):
                if n in needed:
                    needed.update(specs[n]["uses"])
            check(needed <= made.keys(), "missing parent")
            parents = [n for n in made if n in needed]
            functions = [specs[k] for k in parents]+[specs[node]]
            prefix = workflow.join(made[k] for k in parents) if parents else ""
            msg = call["message"]
            if trials[node] == 1:
                check(msg == workflow.context(order["request"], [specs[node]], prefix,
                          b["steps"][node]["approach"], None, "bound-v2"), "first context")
            code = workflow.extract(msg["start"]+call["response"]["text"], prefix)
            src = workflow.join([prefix, code])
            check(d["output"] == v(code) and d["candidate"] == v(src), "raw response")
            first.setdefault(node, code)
            revisions[f"{name}/{node}/{d['trial']}.py"] = src.encode()
        if key == "Tested" and d["node"] != "qa":
            check(d["target"] == v(src) and d["cases"] == v(functions) and node == d["node"], "test binding")
            seen, result = measure(functions, src, code)
            check(result["verdict"] == d["result"]["verdict"] and
                  result["errors"] == d["result"]["errors"], "public replay")
            prior, previous = last.get(node, (None, None))
            if prior is not None:
                check(command and command["previous"] == v(previous) and command["reuse"] == v(prefix),
                      "repair rollback")
                strategy = command.get("strategy", "e4")
                changes.append(transition(node, strategy, prior, seen, call, d, previous == code))
                if mode == "e5":
                    check(command == quality.command(prior, decision, previous, prefix), "repair authorization")
                    feedback = dict(source=previous, errors=last_result["errors"][:4])
                    check(msg == workflow.repair_message(order["request"], specs[node], prefix,
                                                        prior, decision, feedback), "repair prompt")
                else:
                    feedback = dict(source=previous, errors=last_result["errors"][:4])
                    check(msg == workflow.context(order["request"], [specs[node]], prefix,
                              b["steps"][node]["approach"], feedback, "bound-v2"), "legacy prompt")
                command = None
            last[node] = seen, code
            last_result = result
            if mode == "e5":
                check(d["result"] == result, "vector drift")
                refs = {k: v(made[k]) for k in parents}
                decision = quality.decide(seen, prior, trials[node], b["steps"][node]["attempts"],
                                          refs, retain={"boundary"})
                next_event = events[event["seq"]]
                check(next_event["event"] == "Assessment" and next_event["sender"] == next_event["to"] == "L1"
                      and next_event["details"] == dict(observation=seen, decision=decision),
                      "decision replay")
        if key == "StageAccepted":
            check(d["target"] == v(code) and not last[node][0]["failures"], "stage")
            made[node] = code
    check(stats["repairs"] == sum(e["event"] == "Repair" for e in events), "command count")
    check(("first.py" in files) == (first.keys() == specs.keys()), "coverage")
    if "first.py" in files:
        check(files["first.py"] == workflow.join(first.values()).encode(), "first module")
    if stats["status"] == "Delivered":
        from grade_e4 import solution
        pkg = files["delivery.zip"]
        check(solution(pkg) == workflow.join(made.values()).encode(), "unrelated module")
        c, proof, gate = obj("g3"), obj("evidence"), obj("gate")
        check(c["g2"] == v(b) and proof["g3"] == v(c) and proof["g1"] == v(a)
              and proof["result"] == tests[-1]["result"] and proof["result"]["verdict"] == "Pass"
              and gate == dict(evidence=v(proof), target=v(c["artifacts"]), package=h(pkg))
              and obj("permit") == dict(gate=v(gate), package=h(pkg)), "release")
    else:
        check({"delivery.zip", "permit.json", "gate.json"}.isdisjoint(files), "quarantine")
    return changes


def ratio(n, d):
    return round(n/d, 5) if d else None


def repair_stats(changes):
    totals = {key: sum(len(c["change"][key]) for c in changes)
              for key in ("resolved", "remaining", "introduced", "retained", "unobserved", "newly_observed")}
    return dict(**totals, trials=len(changes), identical=sum(c["identical"] for c in changes),
                local_pass=sum(c["local_pass"] for c in changes),
                resolution=ratio(totals["resolved"], totals["remaining"]+totals["resolved"]),
                regression=ratio(totals["introduced"], totals["retained"]+totals["introduced"]),
                input_tokens=sum(c["input_tokens"] for c in changes),
                output_tokens=sum(c["output_tokens"] for c in changes),
                repair_s=round(sum(c["inference_ns"]+c["test_ns"] for c in changes)/1e9, 3))


def metrics(rows, direct):
    def total(k):
        return sum(row[k] for row in rows)
    changes = [x for row in rows for x in row["changes"]]
    elapsed = total("elapsed_ns")
    rejected = [r for r in rows if not r["first"]]
    attempted = [r for r in rows if r["changes"]]
    rescued = sum(r["accepted"] and not r["first"] for r in attempted)
    stats = dict(n=len(rows), initial_failed=len(rejected), initial_missing=total("missing"),
                 attempted=len(attempted), rescued=rescued,
                 cut_without_repair=sum(not r["changes"] for r in rejected),
                 rescue_rate=ratio(rescued, len(rejected)), rework_success=ratio(rescued, len(attempted)),
                 final_failed=len(rows)-total("accepted"), accepted=total("accepted"),
                 final_rate=ratio(total("accepted"), len(rows)), inconclusive=total("inconclusive"),
                 repair_commands=total("commands"), repair=repair_stats(changes),
                 by_strategy={s: repair_stats([c for c in changes if c["strategy"] == s])
                              for s in sorted({c["strategy"] for c in changes})},
                 calls=total("calls"), input_tokens=total("input_tokens"), output_tokens=total("output_tokens"),
                 tools=total("tools"), reuses=total("reused"), intervention=total("intervention"),
                 elapsed_s=round(elapsed/1e9, 3), test_s=round(total("test_ns")/1e9, 3),
                 inference_s=round(total("inference_ns")/1e9, 3), grading_s=round(total("grading_ns")/1e9, 3),
                 other_s=round((elapsed-total("inference_ns")-total("test_ns"))/1e9, 3),
                 stops=Counter(r["reason"] for r in rows if r["reason"]))
    if not direct:
        stats.update(delivered=total("delivered"), escaped=total("false_accept"),
                     escape_rate=ratio(total("false_accept"), total("delivered")),
                     good_per_hour=round(3600e9*total("accepted")/elapsed, 2))
    return stats


def review(group, source=None):
    write = source is not None
    folder = ROOT/group
    path = source/group if write else folder
    runs = load(path, folder, write)
    scores = json.loads((path/"scores.json").read_bytes())
    config = json.loads((path/"settings.json").read_bytes())
    direct = group == "direct"
    check(config["profile"] == PROFILE and config["limits"] == LIMITS, "equipment")
    suite = group.split("/")[0]
    check(config["suite"] == suite, "suite")
    if direct:
        cases = {item[-1]["original"]: item for item in checkpoints()}
        expected = {m+"-"+k for k in cases for m in MODES}
    else:
        arm = group.split("/")[1]
        check(config["loop"] == arm, "wrong arm")
        paths = {f"{arm}-{p.stem}-{seed}": p for p, seed, _ in orders(suite)}
        expected = set(paths)
        rows = list(map(json.loads, (path/"timing.jsonl").read_bytes().splitlines()))
        check([r["run"] for r in rows] == list(paths), "order")
        times = {r["run"]: r for r in rows}
    check(expected == scores.keys() == runs.keys(), "coverage")
    measured, revisions, products = {}, {}, {}
    for name, files in sorted(runs.items()):
        score = scores[name]
        accept(files, score, direct)
        stats = json.loads(files["summary.json"])
        events = list(map(json.loads, files["events.jsonl"].splitlines()))
        check(all(e["run"] == name and e["seq"] == i for i, e in enumerate(events, 1)), "sequence")
        if direct:
            case = cases[name.split("-", 1)[1]]
            meta = case[-1]
            usage, tests = exposure(events, stats, meta["spent"], meta["seed"])
            changes = direct_trace(name, case, files, stats, usage, tests, revisions)
            check(stats["local"] == score["public"] and not score["first"], "repair grade")
            elapsed = stats["elapsed_ns"]
            reason = "" if score["accepted"] else stats["local"]
            initial = meta["initial"]
            mode = stats["mode"]
        else:
            order = json.loads(paths[name].read_bytes())
            row = times[name]
            check(stats == {k: val for k, val in row.items() if k not in ("delivery", "run", "elapsed_ns")}
                  and stats["attachment"] == h(paths[name].read_bytes()) and stats["profile"] == v(PROFILE)
                  and stats["status"] == score["status"] and stats["task"] == score["task"]
                  and name == f'{arm}-{stats["task"]}-{stats["seed"]}', "order metrics")
            usage, tests = exposure(events, stats, {}, stats["seed"])
            changes = order_trace(name, arm, order, files, events, stats, tests, revisions)
            elapsed, reason = row["elapsed_ns"], stats["reason"]
            initial = next((e["details"]["output"] for e in events if e["event"] == "Generated"), None)
            # These frozen cohorts reached the public tool on each repair. Never silently
            # omit anomalous repairs from measured cost or the denominator.
            check(len(changes) == stats["repairs"] and not stats["recoveries"]
                  and all(x["state"] == "ok" for x in usage), "unmeasured repair or transport")
            mode = arm
            if score["delivered"]:
                pkg = files["delivery.zip"]
                check(h(pkg) == row["delivery"], "package")
                products[name+".zip"] = pkg
        check(stats["test_ns"]+stats["inference_ns"] <= elapsed <= (50 if direct else 100)*10**9, "time")
        generated = [e["details"] for e in events if e["event"] == "Generated"]
        actions = [c for c in usage if c["node"] != "plan"]
        first_steps = {g["node"]: [g["output"], v(c["message"])] for c, g in zip(actions, generated)
                       if g["trial"] == 1}
        plans = [v((c["message"], c["response"]["text"])) for c in usage if c["node"] == "plan"]
        measured[name] = dict(mode=mode, first=score["first"], accepted=score["accepted"],
                              missing="first.py" not in files and not direct, reason=reason, changes=changes,
                              first_steps=first_steps, plans=plans, initial=initial, private_hash=score["private_hash"], inconclusive=score["inconclusive"],
                              delivered=score.get("delivered"), false_accept=score.get("false_accept"),
                              commands=sum(e["event"] == "Repair" for e in events), elapsed_ns=elapsed,
                              grading_ns=score["elapsed_ns"], **{k: stats[k] for k in (
                                  "calls", "tools", "input_tokens", "output_tokens", "reused", "test_ns",
                                  "inference_ns", "intervention")})
    if write and products:
        (folder/"products").mkdir()
        for key, blob in products.items():
            equal_file(folder/"products"/key, blob, True)
    check(products == {p.name: p.read_bytes() for p in (folder/"products").glob("*.zip")}, "products")
    retain(folder/"versions.zip", revisions, write)
    equal_file(folder/"changes.json", encode(measured), write)
    summary = {m: metrics([r for r in measured.values() if r["mode"] == m], direct)
               for m in sorted({r["mode"] for r in measured.values()})}
    equal_file(folder/"summary.json", encode(summary), write)
    print(group, {m: [s["initial_failed"], s["rescued"], s["accepted"]] for m, s in summary.items()})
    return measured, summary


def compare(source):
    pairs = {}
    for suite in ("known", "final"):
        left, a = review(suite+"/e4", source)
        right, b = review(suite+"/e5", source)
        common = {"e4": 0, "e5": 0}
        n = same = lost = gained = same_plan = shared = matches = 0
        for name, row in left.items():
            second = right["e5"+name[2:]]
            check(row["private_hash"] == second["private_hash"], "different tests")
            same += row["initial"] is not None and row["initial"] == second["initial"]
            same_plan += bool(row["plans"]) and row["plans"] == second["plans"]
            for key in row["first_steps"].keys() & second["first_steps"].keys():
                shared += 1
                matches += row["first_steps"][key] == second["first_steps"][key]
            if not row["first"] and not second["first"]:
                n += 1
                common["e4"] += bool(row["accepted"] and row["changes"])
                common["e5"] += bool(second["accepted"] and second["changes"])
            lost += row["accepted"] and not second["accepted"]
            gained += second["accepted"] and not row["accepted"]
        pairs[suite] = dict(equal_first_stage=same, equal_plans=same_plan, shared_steps=shared,
                            equal_first_outputs_and_contexts=matches,
                            both_initially_failed=n, rescued_common=common,
                            lost=lost, gained=gained)
    a, b = a["e4"], b["e5"]
    pairs["performance_condition"] = (b["rescued"] > a["rescued"] and a["initial_failed"] > 0
                                      and b["rescue_rate"] > a["rescue_rate"]
                                      and b["accepted"] >= a["accepted"] and b["escaped"] <= a["escaped"]
                                      and b["inconclusive"] == 0 and pairs["known"]["lost"] == 0)
    equal_file(ROOT/"comparison.json", encode(pairs), source is not None)
    print(pairs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--retain", type=Path, help="pack sealed experiment directories once")
    parser.add_argument("--section", choices=("direct", "orders", "all"), default="all")
    args = parser.parse_args()
    if args.section != "orders":
        review("direct", args.retain)
    if args.section != "direct":
        compare(args.retain)
