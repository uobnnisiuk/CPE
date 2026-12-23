"""Reproduce preregistered measurement gates offline. No installation side effects."""
import argparse
from pathlib import Path
from zipfile import ZipFile

from audit_papers import STUDIES
from bench_papers import ORDERS
from cpe.plant import digest, read, require, decode, save_new, encode


def inventory(era):
    root = Path(f"records/e{era}")
    data = decode(read(root/"results.json"))
    ref, modes = STUDIES[era]
    require(data.keys() == set(modes.split()), "missing method")
    for name, arm in data.items():
        path = root/(name+".zip")
        require(digest(read(path)) == arm["archive"] and arm["ref"] == ref, "arm pin")
        rows, totals = arm["orders"], arm["totals"]
        require(rows.keys() == set(ORDERS[era].split()) and not totals["escape"], "inventory")
        with ZipFile(path) as z:
            for task, row in rows.items():
                row["candidate"] = digest(z.read(f"runs/{task}/candidate.zip")) if row["valid"] else None
        for k in totals.keys()-{"good_per_hour"}:
            require(totals[k] == sum(r[k] for r in rows.values()), "total")
    return data


def faster(a, b):
    return a["accepted"]*b["wall_ns"] > b["accepted"]*a["wall_ns"]


def evaluate():
    runs = {e: inventory(e) for e in STUDIES}
    def meets(e, name, *others):
        arm = runs[e][name]
        a = arm["totals"]
        if not any(len(set(row["routes"])) == 2 for row in arm["orders"].values()):
            return False
        for other in others:
            b = runs[e][other]["totals"]
            if not (faster(a, b) and all(a[k] >= b[k] for k in ("accepted", "hits"))):
                return False
        return True

    final = runs[30]
    eligible = [m for m in ("revised", "selected") if meets(30, m, "reader")]
    same = all(all(final["revised"]["orders"][n][k] == final["selected"]["orders"][n][k]
                   for k in ("candidate", "routes", "delivery")) for n in final["reader"]["orders"])

    def performance(m):
        t = final[m]["totals"]
        return t["accepted"], t["hits"], -t["input_tokens"]-t["output_tokens"], -t["wall_ns"]

    kept = "revised" if same and len(eligible) == 2 else max(eligible, key=performance, default="reader")
    arms = [arm for data in runs.values() for arm in data.values()]
    totals = {k: sum(arm["totals"][k] for arm in arms) for k in
              ("calls", "intervention", "tools", "accepted", "escape", "fields", "hits", "elapsed_ns",
               "wall_ns", "input_tokens", "output_tokens", "test_ns", "inference_ns")}
    return dict(distinct_orders=sum(len(d["reader"]["orders"]) for d in runs.values()),
                trials=sum(len(a["orders"]) for a in arms), startup_ns=sum(a["startup_ns"] for a in arms),
                totals=totals, e27=runs[27]["reader"]["totals"]["accepted"] >= 2,
                e28=meets(28, "adaptive", "reader"), e29=meets(29, "revised", "reader", "adaptive"),
                e30=dict(candidates=eligible, same_output_and_routing=same, preferred=kept))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    path = Path("records/e30/decision.json")
    result = evaluate()
    if cli.parse_args().write:
        save_new(path, encode(result))
    require(read(path) == encode(result), "decision drift")
    print(result)
