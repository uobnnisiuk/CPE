"""Offline measurement audit. No model, candidate imports or private cases."""
import argparse
from collections import Counter
from hashlib import sha256
import io
import json
from pathlib import Path
import zipfile


def check(value, reason):
    if not value:
        raise ValueError(reason)


def h(data):
    return sha256(data).hexdigest()


def v(value):
    return h((json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2)+"\n").encode())


def ledgers(directory):
    packed = directory/"ledgers.zip"
    if packed.is_file():
        runs = {}
        with zipfile.ZipFile(packed) as z:
            for path in z.namelist():
                run, file = path.split("/")
                files = runs.setdefault(run, {})
                check(file not in files, "duplicate")
                files[file] = z.read(path)
        return runs
    return {p.name: {f.name: f.read_bytes() for f in p.iterdir()}
            for p in (directory/"plant"/"runs").iterdir()}


def trace(row, files, score, order):
    name = row["run"]
    manifest = files.pop("manifest.json")
    check(h(manifest) == score["manifest"] and
          json.loads(manifest) == {k: h(b) for k, b in files.items()}, "manifest")
    summary = json.loads(files["summary.json"])
    check(summary == {k: x for k, x in row.items() if k not in {"run", "elapsed_ns", "delivery"}},
          "measured summary")
    check(name == f'{row["arm"].lower()}-{row["task"]}-{row["seed"]}', "id")
    events = list(map(json.loads, files["events.jsonl"].splitlines()))
    check(all(e["seq"] == i and e["run"] == name for i, e in enumerate(events, 1)), "events")
    def details(event):
        return [e["details"] for e in events if e["event"] == event]
    usage = details("Inference")
    tests = details("Tested")
    check(len(usage) == row["calls"] <= 6 and len(tests) == row["tools"] <= 10, "calls")
    check(sum(e["elapsed_ns"] for e in tests) == row["test_ns"]
          and sum(e["elapsed_ns"] for e in usage) == row["inference_ns"], "timing")
    check([x["seed"] for x in usage] == list(range(row["seed"], row["seed"]+len(usage))), "seeds")
    check(row["input_tokens"] == sum(x.get("count", 0) for x in usage) and
          row["output_tokens"] == sum(x.get("response", {}).get("output", x.get("maximum", 0))
                                      for x in usage) <= 1800 and
          row["input_tokens"]+row["output_tokens"] <= 10000, "tokens")
    check(0 < row["inference_ns"] + row["test_ns"] <= row["elapsed_ns"] <= 100*10**9, "elapsed")
    check(all(x["device"] == "qwen2.5-3b-instruct-q4_k_m" and
              x.get("count", 0)+x.get("maximum", 0) <= 4096 and
              (x["state"] != "ok" or (x["response"]["input"] == x["count"]
               and x["response"]["seed"] == x["seed"]
               and 0 <= x["response"]["output"] <= x["maximum"] <= (220 if x["node"] == "plan" else 520)))
              for x in usage), "device budget")
    check(row["plan_calls"] == sum(x["node"] == "plan" for x in usage), "planning")
    check(row["repairs"] == len(details("Repair")) and
          row["recoveries"] == len(details("Recovery")), "loops")
    policy = json.loads(files.get("g2.json", b"{}")).get("normalization", "prefix-v1")
    made, first = {}, {}
    generated = details("Generated")
    coding = [x for x in usage if x["node"] != "plan" and x["state"] == "ok"]
    check(len(coding) == len(generated), "candidate count")
    specs = {f["name"]: f for f in order["functions"]}
    for call, draft in zip(coding, generated):
        node = call["node"]
        check(node == draft["node"], "node")
        raw = (call["message"].get("start", "")+call["response"]["text"]).strip()+"\n"
        if node != "module":
            needed = set(specs[node]["uses"])
            for key in reversed(made):
                if key in needed:
                    needed.update(specs[key]["uses"])
            parents = [k for k in made if k in needed]
            check(needed <= made.keys(), "parent work")
            prefix = "\n\n".join(made[k].strip() for k in parents)+"\n"
            if parents and raw.startswith(prefix+"\n"):
                raw = raw[len(prefix):].lstrip("\n")
            elif parents and policy == "bound-v2" and raw.endswith("\n\n"+prefix):
                raw = raw[:-len(prefix)].rstrip("\n")+"\n"
        check(v(raw) == draft["output"], "device to output")
        first.setdefault(node, raw)
        made[node] = raw
    def module(data):
        return ("\n\n".join(x.strip() for x in data.values() if x.strip()).strip()+"\n").encode()
    check(("first.py" in files) == (bool(first) and (row["arm"] == "A" or first.keys() == specs.keys())),
          "first coverage")
    if "first.py" in files:
        check(module(first) == files["first.py"], "first candidate")
    delivered = row["status"] == "Delivered"
    check(delivered == score["delivered"] == ("delivery.zip" in files)
          and row["status"] == score["status"] and score["task"] == row["task"], "delivery")
    if not delivered:
        check({"gate.json", "permit.json"}.isdisjoint(files) and not row["delivery"], "non-release")
    else:
        check(h(files["delivery.zip"]) == row["delivery"], "package")
        with zipfile.ZipFile(io.BytesIO(files["delivery.zip"])) as z:
            check(z.namelist() == ["solution.py"] and z.read("solution.py") == module(made), "product")
        if row["arm"] == "B":
            def get(key):
                return json.loads(files[key+".json"])
            a, b, c = map(get, ("g1", "g2", "g3"))
            check(a["parent"] == v(get("objective")) and b["g1"] == v(a) and c["g2"] == v(b)
                  and a["inputs"]["order"] == row["attachment"], "three graphs")
            check(c["artifacts"] == {"solution.py": h(module(made))}, "artifact")
            proof, gate, permit = map(get, ("evidence", "gate", "permit"))
            check(proof["g1"] == v(a) and proof["g3"] == v(c) and proof["result"]["verdict"] == "Pass"
                  and gate == dict(evidence=v(proof), target=v(c["artifacts"]), package=row["delivery"])
                  and permit == dict(gate=v(gate), package=row["delivery"]), "approval")
            phases = "Produced Inspected evidence gate ProductAccepted permit Permitted Delivered".split()
            check([e["event"] for e in events if e["event"] in phases] == phases, "order")
            check([e["action"] for e in details("authorized")] == [
                *("accept-"+n for n in made), "integrate", "accept", "authorize", "provide"], "governance")
    return dict(plan_ns=sum(x["elapsed_ns"] for x in usage if x["node"] == "plan"),
                revised=sum(d["trial"] > 1 for d in generated),
                truncated=sum(x.get("response", {}).get("limit", False) for x in usage),
                plan_tokens=sum(x.get("count", 0)+x.get("response", {}).get("output", 0)
                                for x in usage if x["node"] == "plan"))


def metrics(rows):
    def total(k):
        return sum(r[k] for r in rows)
    revised = [r for r in rows if r["revised"]]
    elapsed = total("elapsed_ns")
    return dict(n=len(rows), first=total("initial"), delivered=total("delivered"),
                accepted=total("accepted"), escaped=total("false_accept"),
                revised_orders=len(revised), repair_success=sum(x["accepted"] for x in revised),
                rewrites=total("revised"), repair_commands=total("repairs"),
                plan_ok=total("plan_ok"), plan_calls=total("plan_calls"), plan_tokens=total("plan_tokens"),
                rejected=total("rejected"), reused=total("reused"), recoveries=total("recoveries"),
                calls=total("calls"), input_tokens=total("input_tokens"), output_tokens=total("output_tokens"),
                tools=total("tools"), intervention=total("intervention"), truncated=total("truncated"),
                elapsed_s=round(elapsed/1e9, 3), inference_s=round(total("inference_ns")/1e9, 3),
                plan_s=round(total("plan_ns")/1e9, 3),
                unsuccessful_s=round(sum(r["elapsed_ns"] for r in rows if not r["accepted"])/1e9, 3),
                inconclusive=total("inconclusive"),
                tests_s=round(total("test_ns")/1e9, 3), acceptance_s=round(total("grading_ns")/1e9, 3),
                other_s=round((elapsed-total("inference_ns")-total("test_ns"))/1e9, 3),
                good_per_hour=round(total("accepted")*3600e9/elapsed, 2),
                end_states=Counter(r["status"] for r in rows))


def audit(path):
    config = json.loads((path/"settings.json").read_bytes())
    check(v(config["profile"]) == "9973a2839c3aa15ada0f0e982c6ab3fe253cf6d5c0c2ccb6daa9a7117039532e",
          "experiment device profile")
    check(config["limits"] == dict(calls=6, tokens=10000, seconds=100, tools=10,
                                    context=4096, output=1800), "protocol limits")
    check(config["suite"] in {"main", "discovery", "holdout", "post"} and
          (("normalization" in config) == (config["suite"] != "main")), "suite")
    folder = "main" if config["suite"] == "post" else config["suite"]
    tasks = sorted((Path("examples/e4")/folder).glob("*.json"))
    rows = list(map(json.loads, (path/"timing.jsonl").read_bytes().splitlines()))
    expected = [f"{a}-{p.stem}-{seed}" for rep, seed in enumerate((71, 193)) for i, p in enumerate(tasks)
                for a in ("ab" if (rep+i)%2 == 0 else "ba")]
    if "normalization" in config:
        if config["suite"] == "discovery":
            tasks = [Path("examples/e4/main/delta.json")]
            expected = ["b-delta-71"]
        else:
            expected = [name for name in expected if name.startswith("b-")]
    check([r["run"] for r in rows] == expected, "incomplete or reordered trial")
    runs = ledgers(path)
    scores = json.loads((path/"scores.json").read_bytes())
    check(set(expected) == runs.keys() == scores.keys(), "missing measurement")
    if (path/"ledgers.zip").exists():
        copies = {p.stem: p.read_bytes() for p in (path/"products").glob("*.zip")}
        check(copies == {n: f["delivery.zip"] for n, f in runs.items() if "delivery.zip" in f},
              "exported products")
    for row in rows:
        name = row["run"]
        score = scores[name]
        raw = (tasks[0].parent/(row["task"]+".json")).read_bytes()
        check(row["attachment"] == h(raw) and row["profile"] == v(config["profile"]), "version")
        if "normalization" in config and "g2.json" in runs[name]:
            check(json.loads(runs[name]["g2.json"])["normalization"] == config["normalization"], "policy")
        check(score["false_accept"] == (score["delivered"] and "Fail" in (score["public"], score["private"]))
              and score["inconclusive"] == any(x == "Inconclusive" for x in score.values()), "outcome")
        for prefix, present in (("first_", "first.py" in runs[name]), ("", "delivery.zip" in runs[name])):
            for source in ("public", "private"):
                key = prefix+source
                check(score[key] in ({"Pass", "Fail", "Inconclusive"} if present else {"NotRun"}), "test state")
                if score[key] == "Pass":
                    fs = json.loads(raw)["functions"]
                    check(score[key+"_checked"] == sum(len(f["tests"]) for f in fs) if source == "public"
                          else score[key+"_checked"] >= 5*len(fs), "test coverage")
        extra = trace(row, runs[name], score, json.loads(raw))
        check(score["accepted"] == (score["public"] == score["private"] == "Pass")
              and score["first"] == (score["first_public"] == score["first_private"] == "Pass"),
              "scoring")
        row.update(inconclusive=score["inconclusive"], initial=score["first"], accepted=score["accepted"], delivered=score["delivered"],
                   false_accept=score["false_accept"], grading_ns=score["elapsed_ns"], **extra)
    return {arm: metrics([r for r in rows if r["arm"] == arm]) for arm in sorted({r["arm"] for r in rows})}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.results), sort_keys=True, indent=2))
