"""Offline selection and end-to-end comparison. All orders contribute to cost."""
from collections import Counter
from pathlib import Path
import sys

from audit_e5 import accept
from cpe.generative.llama import Local
from cpe.plant import audit, decode, digest, encode, read, require, version
from grade_e7 import PINS as KNOWN_PINS
from grade_e9 import PINS, PUBLIC_HASHES
from line_e9 import KNOWN, FINAL, NEW, PUBLIC

SCREEN = {"screen-q4km": ("q4km","whole"), "screen-q40": ("q40","whole")}


def measure(folder, plan, final=False):
    order_set, public = (FINAL, NEW) if final else (KNOWN, PUBLIC)
    return measure_orders(folder, plan, order_set, public, PINS if final else KNOWN_PINS,
                          PUBLIC_HASHES if final else None, 12 if final else 10)


def measure_orders(folder, plan, order_set, public, pins, hashes, held_count):
    """Use the E9 accounting rules with an explicitly pinned set of orders."""
    station, harness = plan
    meta = decode(read(folder/"installation.json"))
    require(meta["station"] == station and meta["profile"] == Local(station).profile and
            meta["harness"] == harness and meta["seed"] == 71 and meta["startup_ns"] > 0, "setup")
    times = list(map(decode, read(folder/"time.jsonl").splitlines()))
    grade = decode(read(folder/"grade.json"))
    require([t["run"] for t in times] == list(order_set) and set(order_set) == grade.keys()
            == {d.name for d in (folder/"runs").iterdir()}, "group")
    require(version({k: s["private_hash"] for k,s in grade.items()}) ==
            pins, "test set")
    counts, measurements = Counter(), {}
    for t in times:
        key = t["run"]
        elapsed = t["duration_ns"]
        path, g = folder/"runs"/key, grade[key]
        manifest = audit(path)
        files = {p.name: read(p) for p in path.iterdir()}
        accept(files, g, False)
        row, g2 = (decode(files[k+".json"]) for k in ("summary", "g2"))
        plugin = g2["plugins"]["slots"]
        public_hash = digest(read(public/(key+".json")))
        require(g["status"] == row["status"] and g["task"] == key == row["task"]
                and row["attachment"] == public_hash and (hashes is None or public_hash == hashes[key])
                and row["arm"] == "B" and row["seed"] == 71 and row["plan_calls"] == 0
                and row["profile"] == version(meta["profile"]) and g2["route"] == "single"
                and plugin["harness"]["id"] == harness and plugin["optimizer"]["id"] == "standard"
                and plugin["graph"]["id"] == "serial" and not row["intervention"], "contract")
        require(g["delivered"] == ("delivery.zip" in manifest) == ("permit.json" in manifest)
                == ("gate.json" in manifest), "shipment")
        for prefix in ("first_", ""):
            if g[prefix+"private"] == "Pass":
                require(g[prefix+"private_checked"] == held_count, "coverage")
        overhead = elapsed-row["inference_ns"]-row["test_ns"]
        require(overhead >= 0 and 0 < elapsed and
                (elapsed <= 100*10**9 or not g["delivered"]), "elapsed")
        events = list(map(decode, files["events.jsonl"].splitlines()))
        faults = [e["details"] for e in events if e["event"] == "Inference" and e["details"]["state"] == "fault"]
        counts.update({k: row[k] for k in ("input_tokens","output_tokens","calls","tools","repairs",
                                         "recoveries","intervention","inference_ns","test_ns")})
        counts.update(elapsed_ns=elapsed, control_ns=overhead, grading_ns=g["elapsed_ns"],
                      first=g["first"], delivered=g["delivered"], accepted=g["accepted"],
                      escapes=g["false_accept"], inconclusive=g["inconclusive"], faults=len(faults),
                      charged_reserve=sum(f.get("maximum",0) for f in faults),
                      reworked=bool(row["repairs"]), rescued=g["accepted"] and not g["first"],
                      unsuccessful_ns=0 if g["accepted"] else elapsed)
        measurements[key] = dict(status=row["status"], reason=row["reason"], first=g["first"],
                                 accepted=g["accepted"], calls=row["calls"], repairs=row["repairs"],
                                 elapsed_ns=elapsed, tokens=row["input_tokens"]+row["output_tokens"],
                                 first_sha256=manifest.get("first.py"), delivery=manifest.get("delivery.zip"))
    n = len(times)
    counts.update(n=n, failed=n-counts["accepted"], initial_failed=n-counts["first"],
                  tokens=counts["input_tokens"]+counts["output_tokens"])
    total = {k[:-3]+"_s" if k.endswith("_ns") else k: v/1e9 if k.endswith("_ns") else v
             for k,v in counts.items()}
    total.update(startup_s=meta["startup_ns"]/1e9,
                 good_per_hour=3600*counts["accepted"]/total["elapsed_s"],
                 cold_per_hour=3600*counts["accepted"]/(total["elapsed_s"]+meta["startup_ns"]/1e9))
    return dict(total=total, runs=measurements)


def rank(arm):
    s = arm["total"]
    return (not (s["escapes"] or s["inconclusive"]), s["accepted"], s["good_per_hour"], -s["elapsed_s"])


def select(root):
    known = {k:measure(root/k, plan) for k,plan in SCREEN.items()}
    station = SCREEN[max(known, key=lambda k: rank(known[k]))][0]
    plans = dict(SCREEN)
    for name in ("legacy", station):
        key = "fit-"+name
        plans[key] = (name,"compact")
        known[key] = measure(root/key, plans[key])
    keys = ("screen-"+station, "fit-"+station, "fit-legacy")
    best = max(keys, key=lambda k: rank(known[k]))
    return dict(known=known, selected=best, recipe=list(plans[best]))


def results(root):
    data = select(root)
    arms = {"standard": ("legacy","whole"), "candidate": data["recipe"]}
    metrics = {k:measure(root/k, plan, True) for k,plan in arms.items()}
    old, new = (metrics[k]["total"] for k in arms)
    before, after = [{k for k,v in arm["runs"].items() if v["accepted"]} for arm in metrics.values()]
    checks = dict(no_escape=not new["escapes"], conclusive=not new["inconclusive"],
                  no_loss=before <= after, speed=new["good_per_hour"] >= old["good_per_hour"],
                  gain=(new["accepted"] > old["accepted"] or
                        new["good_per_hour"] > 0 and new["good_per_hour"] >= 1.05*old["good_per_hour"]))
    data.update(final=metrics, gained=sorted(after-before), lost=sorted(before-after),
                checks=checks, numeric_pass=all(checks.values()), governance_and_regression="separate")
    return data


if __name__ == "__main__":
    root = Path(sys.argv[1])
    result = select(root) if sys.argv[2:] == ["--select"] else results(root)
    print(encode(result).decode(), end="")
