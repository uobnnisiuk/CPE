"""Compare sealed library runs within order and seed after studio_evidence check.

Call and draft prefixes ignore timing. The G3 path also captures decisions
between calls, including edits without an inference. Elapsed trial times run
from production start. Independent exam time is outside the production meter.
"""
from itertools import combinations, zip_longest
from pathlib import Path
import sys
from zipfile import ZipFile

from bench_playbook import schedule
from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.comparison import OPERATING
from cpe.studio.lineage import Lineage
from study_capacity176 import compare, measure
from study_impact212 import opportunity
from study_outcome import receipts
from study_workshop import ordered


ORDERS = {"q1": "ordinary", "q2": "targeted"}
STYLES = ("unit", "adapt", "compose")
INTERVENTIONS = ("trimming", "reduction", "dependency-order", "automatic", "handoff", "connection")


def observations(root, mode, key, row, signature):
    order, book, calls = receipts(root, mode, key)
    logs, products, path = [], [], []
    for entry, call in zip(row["calls"], calls, strict=True):
        entry.update(number=call["number"], elapsed_ns=call["elapsed_ns"])
        logs.append(dict(node=call["node"], state=call["state"], seed=call["seed"],
                         message=version(call["message"]), maximum=call.get("maximum"),
                         response=version(call.get("response"))))
    kinds = INTERVENTIONS + (("persistence","retest") if root.name=="e218" else ())
    if root.name=="e220":
        kinds += ("scope-test",)
    if root.name=="e222":
        kinds += ("preparation","check-spec","check-source","check-result","check-use")
    row.update(interventions={k: [] for k in kinds}, exposures=[], has_book=bool(book))
    if book:
        for trial, d in zip(row["trials"], book["attempts"], strict=True):
            source = version(d["text"])
            products.append(dict(source=source, selected=d["selected"], screen=version(d["screen"])))
            trial.update(opportunity=opportunity(order, d), layout=d["trace"]["calls"],
                         gained=d["added"], lost=d["lost"], source=source, base=d["base"])
        graph = Lineage(**book["trial_graph"])
        graph.check()
        completed = 0
        for node in ordered(graph):
            kind, value = node["kind"], node["value"]
            path.append(dict(kind=kind, ref=version(node), after_trial=completed))
            if kind == "retention":
                require(book["attempts"][completed]["decision"] == version(node), "retention order")
                completed += 1
            if kind in kinds:
                row["interventions"][kind].append(value)
                event = dict(kind=kind, after_trial=completed, number=len(row["interventions"][kind]))
                if kind == "handoff":
                    matches = [i for i, call in enumerate(logs, 1) if call["message"] == value["message"]]
                    require(len(matches) == 1, "unbound choice")
                    event["call"] = matches[0]
                row["exposures"].append(event)
        require(completed == len(products), "incomplete history")
    final = products[row["selected"]-1] if row["selected"] else {}
    row["final_source"] = final.get("source")
    return dict(calls=logs, drafts=products, g3=path, first=signature,
                final=dict(product=row["final_source"], screen=final.get("screen"), grade=row["final"]))


def prefix(left, right):
    for i, (a, b) in enumerate(zip_longest(left, right)):
        if a != b:
            fields = [k for k in a if a[k] != b[k]] if a and b else ["length"]
            return i, dict(number=i+1, fields=fields, left=a, right=b)
    return len(left), None


def pair(modes, rows, evidence):
    result = dict(modes=modes, first=compare([evidence[m]["first"] for m in modes]),
                  final=compare([evidence[m]["final"] for m in modes]), departures={},
                  shipped=[m for m in modes if rows[m]["delivered"]])
    for kind in ("calls", "drafts", "g3"):
        common, diff = prefix(*(evidence[m][kind] for m in modes))
        result["common_"+kind] = common
        result["departures"][kind] = diff
    return result


def report(root, *, targeted=False, intervention=False, reapply=False, checks=False):
    cohort = {"q1":"targeted"} if targeted else ORDERS
    styles = ("unit","compose") if targeted else STYLES
    if intervention:
        require(not targeted and root.name=="e218","wrong intervention cohort")
        cohort = {"q1":"stateful"}
        styles = ("unit","falsify")
    if reapply:
        require(not targeted and not intervention and root.name=="e220","wrong reapply cohort")
        cohort = {"q1":"stateful"}
        styles = ("unit","reapply")
    if checks:
        require(not (targeted or intervention or reapply) and root.name=="e222","wrong checks cohort")
        cohort = {"q1":"stateful"}
        styles = ("unit","modeltest","informedtest","informedunit")
    campaign = decode(read(root/"campaign.json"))
    results = decode(read(root/"results.json"))
    modes = campaign["modes"]
    expected = ["base"+s+"a" for s in styles] + ["base"+s+"b" for s in reversed(styles)]
    require(modes == expected and set(modes) == results["archives"].keys() == results["arms"].keys(),
            "incomplete comparison")
    sequence = schedule(modes, cohort)
    orders = {key: dict(stratum=label, arms={}, pairs={}) for key, label in cohort.items()}
    profiles, limits = {}, {}
    evidence = {key: {} for key in ORDERS}
    for mode in modes:
        size, _, seed = OPERATING[mode]
        path = root/(mode+".zip")
        require(digest(read(path)) == results["archives"][mode]
                and results["arms"][mode].keys() == orders.keys(), "archive coverage")
        with ZipFile(path) as archive:
            for key, order in orders.items():
                record = results["arms"][mode][key]
                row, sig, pin, kind, obj = measure(root, archive, campaign["cohort"], mode, key, record)
                require(obj["seed"] == seed and row["sequence"] == sequence[mode, key]
                        and kind == "library" and pin == order.setdefault("input", pin)
                        and obj["installation"] == profiles.setdefault(size, obj["installation"])
                        and obj["limits"] == limits.setdefault("common", obj["limits"]),
                        "equipment, sequence or order")
                row.update(seed=seed, exam_ns=record["exam_ns"])
                row["resources"].update({k: record["usage"][k] for k in ("inference_ns", "test_ns")})
                row["trial_ns"] = decode(archive.read(key+".json")).get("trial_ns", [])
                evidence[key][mode] = observations(root, mode, key, row, sig)
                order["arms"][mode] = row
    for key, order in orders.items():
        for suffix in ("a", "b"):
            group = order["pairs"]["base"+suffix] = {}
            for a, b in combinations(styles, 2):
                names = ["base"+s+suffix for s in (a, b)]
                group[a+"_"+b] = pair(names, order["arms"], evidence[key])
    return dict(models=profiles, limits=limits, orders=orders)


if __name__ == "__main__":
    require(sys.argv[2:] in ([],["--targeted"],["--intervention"],["--reapply"],["--checks"]),"design")
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]),targeted="--targeted" in sys.argv,
                                       intervention="--intervention" in sys.argv, reapply="--reapply" in sys.argv, checks="--checks" in sys.argv)))
