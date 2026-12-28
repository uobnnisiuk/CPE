"""Post-seal 4B comparisons, using only the public E182–184 and E186–187 receipts.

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
COHORTS = {"e182":["j1","j2","j3","j4"], "e183":["k1","k2"], "e184":["l1","l2"],
           "e186":["m1","m2","m3","m4"],"e187":["n1","n2"],"e189":["p1","p2","p3"],"e191":["r1","r2"]}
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


def match(a, b, styles=GENERATION_PAIR):
    present = {style+"_sat": row is not None for style,row in zip(styles,(a,b),strict=True)}
    if a is None or b is None:
        return dict(**present, same_prefix=None)
    return dict(**present, same_prefix=a == b,
                calls=[len(a["calls"]), len(b["calls"])],
                **{"same_"+k:a[k] == b[k] for k in a})


def checker_history(events):
    """Split at the first returned use-test. This says nothing about its validity."""
    prefix, after, source = [], [], None
    for event in events:
        kind, data = event["event"], event["details"]
        if kind == "Execute":
            step = data["step"]
            name = step["action"]
            record = version([name, step["role"], step["inputs"]])
        elif kind in ("Inference", "Tool"):
            name = data["node"] if kind == "Inference" else data["device"]
            if kind == "Tool" and name == "independent/1":
                break
            record = version({k:v for k,v in data.items() if k != "elapsed_ns"})
        else:
            continue
        (prefix if source is None else after).append((kind, name, record))
        if (source is None and kind == "Inference" and name == "use-test"
                and data["state"] == "ok"):
            source = version(data["message"]["start"] + data["response"]["text"])
    return (prefix, source, after) if source is not None else None


def checker_match(a, b, pair=("reuse","forward")):
    result = {pair[0]:a is not None,pair[1]:b is not None,"same_prefix":None}
    if a is None or b is None:
        return result
    left, right = a[2], b[2]
    n = next((i for i, (x, y) in enumerate(zip(left,right)) if x != y),
             min(len(left),len(right)))
    result.update(same_prefix=a[0] == b[0], same_source=a[1] == b[1],
                  same_after=left == right, common_events_after=n)
    if left != right:
        # An identical operation name can still mean different inputs or results.
        result["first_difference_after"] = {
            style:list(rows[n][:2]) if n < len(rows) else None
            for style,rows in zip(pair,(left,right),strict=True)}
    return result


def delivery(orders, style):
    by_seed = [{k for k, o in orders.items() if o["arms"]["base"+style+s]["delivered"]}
               for s in SEEDS]
    both, either = set.intersection(*by_seed), set.union(*by_seed)
    rows = [o["arms"]["base"+style+s] for o in orders.values() for s in SEEDS]
    return dict(**summarize(rows), both=sorted(both), either=sorted(either),
                one_seed_only=sorted(either-both))


def through_grid(events):
    """All interactions up to and including the first bounded enumeration."""
    from cpe.studio import finite
    actions = []
    for event in events:
        kind, data = event["event"], event["details"]
        if kind=="Execute":
            step = data["step"]
            actions.append(version([kind,step["action"],step["role"],step["inputs"]]))
        if kind in ("Inference","Tool"):
            actions.append(version([kind,{k:v for k,v in data.items() if k!="elapsed_ns"}]))
            if kind=="Tool" and data["device"]==finite.DEVICE.identity:
                return version(actions)
    return None


def report(root):
    keys = COHORTS[root.name]
    styles = STYLES+(("joint",) if root.name=="e183" else ())
    pair_styles = GENERATION_PAIR
    if root.name=="e184":
        styles = ("plain","scope","reuse")
        pair_styles = ("scope","reuse")
    if root.name in ("e186","e187","e189","e191"):
        styles = ("reuse","compact","forward","fresh")
        pair_styles = ("reuse","forward")
    if root.name=="e187":
        styles = ("reuse","fresh","clauses")
        pair_styles = ("fresh","clauses")
    if root.name=="e189":
        styles = ("fresh","clauses","contrast")
        pair_styles = ("fresh","contrast")
    if root.name=="e191":
        styles = pair_styles = ("fresh","predict")
    modes = ["base"+s+"a" for s in styles]+["base"+s+"b" for s in reversed(styles)]
    campaign = decode(read(root/"campaign.json"))
    grades = decode(read(root/"results.json"))
    require(campaign["modes"] == modes and grades["arms"].keys() == set(modes)
            == grades["archives"].keys(), "cohort")
    sequence = schedule(modes, keys)
    signatures, inputs, shared, windows, queries = {}, {}, {}, {}, {}
    checks, grids = {}, {}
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
                if root.name=="e189":
                    events = archive.read(key+"/runs/job/events.jsonl").splitlines()
                    grids[key,mode] = through_grid(map(decode,events))
                if mode[4:-1] in pair_styles:
                    events = archive.read(key+"/runs/job/events.jsonl").splitlines()
                    windows[key, mode] = generation(map(decode, events))
                    if root.name in ("e184","e186","e187","e189","e191"):
                        queries[key,mode] = generation(map(decode,events),first_query=True)
                    if root.name in ("e186","e187","e189","e191"):
                        checks[key,mode] = checker_history(map(decode,events))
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
            through_sat = match(windows[key, a], windows[key, b], pair_styles)
            if root.name in ("e184","e186","e187","e189","e191"):
                x,y = queries[key,a],queries[key,b]
                through_sat["same_first_query"] = x==y if x and y else None
            initial = contrast(order["arms"][a]["trace"], order["arms"][b]["trace"])
            pair = dict(first=first, initial=initial, generation=through_sat)
            if root.name in ("e186","e187","e189","e191"):
                pair["checker"] = checker_match(checks[key,a], checks[key,b], pair_styles)
            if root.name=="e189":
                ids = {style:grids[key,"base"+style+s] for style in styles}
                pair["first_grid"] = dict(inputs=ids,same=len(set(ids.values()))==1
                                          if all(ids.values()) else None)
            order["pairs"][str(seed)] = pair
            pairs.append(pair)
    matches = dict(n=len(pairs), generation_pair=list(pair_styles),
                   first=sum(all(v is True for v in p["first"].values()) for p in pairs),
                   both_sat=sum(p["generation"]["same_prefix"] is not None for p in pairs),
                   same_prefix=sum(p["generation"]["same_prefix"] is True for p in pairs),
                   same_offers=sum(p["generation"].get("same_offers") is True for p in pairs))
    if root.name in ("e186","e187","e189","e191"):
        both = [p["checker"] for p in pairs if p["checker"]["same_prefix"] is not None]
        matches.update(same_first_query=sum(p["generation"]["same_first_query"] is True
                                            for p in pairs),
                       both_checker=len(both),
                       same_checker_source=sum(c["same_source"] for c in both),
                       same_checker_prefix=sum(c["same_prefix"] for c in both),
                       changed_after_same_prefix=sum(c["same_prefix"] and not c["same_after"]
                                                     for c in both))
    return dict(orders=orders, totals=counts, combined=combined, overall=overall,
                paired=comparisons, matches=matches, **shared)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]))))
