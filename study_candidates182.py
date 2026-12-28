"""Post-seal 4B comparisons, using only the public E182–184 receipts.

Rows group by order and starting seed. The generation comparison ends at the
first SAT, before binding, candidate testing or selection. Missing SATs never
count as matched offers. Time in the resource totals includes production and
replay, but not the independent exam. Run after studio_evidence check.
"""
from itertools import combinations
from pathlib import Path
import sys
from zipfile import ZipFile

from bench_playbook import schedule
from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import smt
from cpe.studio.operating import RESERVE
from study_capacity176 import compare, measure
from study_capacity179 import SEEDS, paired, summarize
from study_formula179 import contrast, trace
from study_outcome import receipts


STYLES = ("plain", "visible", "probe", "scope")
COHORTS = {"e182":["j1","j2","j3","j4"], "e183":["k1","k2"], "e184":["l1","l2"]}
GENERATION_PAIR = ("plain", "probe")


def generation(events, *, first_query=False):
    """Compare actual operations and calls, omitting timestamps and arm-dependent plan IDs."""
    actions, calls, tools = [], [], []
    for event in events:
        kind, data = event["event"], event["details"]
        if kind == "Execute":
            step = data["step"]
            actions.append((step["action"], step["role"], step["inputs"]))
        if kind in ("Inference", "Tool"):
            record = version({k:v for k,v in data.items() if k != "elapsed_ns"})
            if kind == "Inference":
                calls.append(record)
                continue
            tools.append(record)
            if data["device"] in (smt.DEVICE.identity, RESERVE.identity):
                result = data["result"]
                if first_query:
                    return dict(actions=actions,calls=calls,tools=tools,status=result["status"])
                if result["status"] == "sat":
                    return dict(actions=actions, calls=calls, tools=tools,
                                offers=version([result["model"], result.get("alternative")]))
    return None


def match(a, b):
    if a is None or b is None:
        return dict(plain_sat=a is not None, probe_sat=b is not None, same_prefix=None)
    return dict(plain_sat=True, probe_sat=True, same_prefix=a == b,
                calls=[len(a["calls"]), len(b["calls"])],
                **{"same_"+k:a[k] == b[k] for k in a})


def delivery(orders, style):
    by_seed = [{k for k, o in orders.items() if o["arms"]["base"+style+s]["delivered"]}
               for s in SEEDS]
    both, either = set.intersection(*by_seed), set.union(*by_seed)
    rows = [o["arms"]["base"+style+s] for o in orders.values() for s in SEEDS]
    return dict(**summarize(rows), both=sorted(both), either=sorted(either),
                one_seed_only=sorted(either-both))


def report(root):
    keys = COHORTS[root.name]
    styles = STYLES+(("joint",) if root.name=="e183" else ())
    pair_styles = GENERATION_PAIR
    if root.name=="e184":
        styles = ("plain","scope","reuse")
        pair_styles = ("scope","reuse")
    modes = ["base"+s+"a" for s in styles]+["base"+s+"b" for s in reversed(styles)]
    campaign = decode(read(root/"campaign.json"))
    grades = decode(read(root/"results.json"))
    require(campaign["modes"] == modes and grades["arms"].keys() == set(modes)
            == grades["archives"].keys(), "cohort")
    sequence = schedule(modes, keys)
    signatures, inputs, shared, windows, queries = {}, {}, {}, {}, {}
    orders = {key:dict(arms={}, pairs={}) for key in keys}
    for mode in modes:
        path = root/(mode+".zip")
        require(digest(read(path)) == grades["archives"][mode]
                and grades["arms"][mode].keys() == set(keys), "coverage")
        with ZipFile(path) as archive:
            for key in keys:
                row, sig, pin, kind, objective = measure(root, archive, campaign["cohort"],
                                                         mode, key, grades["arms"][mode][key])
                require(pin == inputs.setdefault(key, pin) and kind == "design"
                        and row["sequence"] == sequence[mode, key] and objective["seed"] == SEEDS[mode[-1]]
                        and objective["limits"]["calls"] == 5, "unmatched job")
                for k in ("installation", "limits"):
                    require(shared.setdefault(k, objective[k]) == objective[k], "different equipment")
                row["trace"] = trace(*receipts(root, mode, key), mode[4:-1])
                signatures[key, mode] = sig
                orders[key]["arms"][mode] = row
                if mode[4:-1] in pair_styles:
                    events = archive.read(key+"/runs/job/events.jsonl").splitlines()
                    windows[key, mode] = generation(map(decode, events))
                    if root.name=="e184":
                        queries[key,mode] = generation(map(decode,events),first_query=True)
    counts = {m:summarize([o["arms"][m] for o in orders.values()]) for m in modes}
    combined = {style:delivery(orders, style) for style in styles}
    overall = summarize([row for o in orders.values() for row in o["arms"].values()])
    comparisons = {str(seed): [paired(orders, signatures, counts, "base"+a+s, "base"+b+s)
                               for a, b in combinations(styles, 2)] for s, seed in SEEDS.items()}
    pairs = []
    for key, order in orders.items():
        for s, seed in SEEDS.items():
            first = compare([signatures[key, "base"+style+s] for style in styles])
            a, b = ("base"+style+s for style in pair_styles)
            through_sat = match(windows[key, a], windows[key, b])
            if root.name=="e184":
                through_sat["scope_sat"] = through_sat.pop("plain_sat")
                through_sat["reuse_sat"] = through_sat.pop("probe_sat")
                x,y = queries[key,a],queries[key,b]
                through_sat["same_first_query"] = x==y if x and y else None
            initial = contrast(order["arms"][a]["trace"], order["arms"][b]["trace"])
            pair = dict(first=first, initial=initial, generation=through_sat)
            order["pairs"][str(seed)] = pair
            pairs.append(pair)
    matches = dict(n=len(pairs), generation_pair=list(pair_styles),
                   first=sum(all(v is True for v in p["first"].values()) for p in pairs),
                   both_sat=sum(p["generation"]["same_prefix"] is not None for p in pairs),
                   same_prefix=sum(p["generation"]["same_prefix"] is True for p in pairs),
                   same_offers=sum(p["generation"].get("same_offers") is True for p in pairs))
    return dict(orders=orders, totals=counts, combined=combined, overall=overall,
                paired=comparisons, matches=matches, **shared)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]))))
