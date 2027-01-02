"""Post-seal comparison of commissioned parts, linked trials and deliveries.

Run after studio_evidence check. Trial passed and first/any/final are independent
grades. Public IDs index the original tests in API order, starting at one.
Piece checks use local case numbers. A trial's losses are relative to its live
base, even when the proposal was rejected. Last and retained may differ.
Meter totals include failed work. Independent examination is timed separately.
"""
from pathlib import Path
import sys
from zipfile import ZipFile

from bench_playbook import schedule
from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import branching
from cpe.studio.comparison import OPERATING
from cpe.studio.lineage import Lineage
from study_capacity176 import compare, measure
from study_outcome import receipts
from study_workshop import ordered


def decisions(book):
    graph = Lineage(**book["trial_graph"])
    graph.check()
    drafts = book["attempts"]
    pieces, changes, assemblies = [], [], {}
    completed = 0
    for node in ordered(graph):
        kind, value = node["kind"], node["value"]
        if kind == "retention":
            draft = drafts[completed]
            require(draft["decision"] == version(node) and draft["selected"] == value["selected"],
                    "retention drift")
            completed += 1
        elif kind == "piece-result":
            pieces.append(dict(after_trial=completed, **{k: value[k] for k in
                               ("target", "kind", "outcome", "checked")}))
        elif kind == "composition":
            options = value["candidates"]
            if "source" in value:
                origin = graph.get(value["source"])["kind"]
            else:
                review, = [graph.get(r) for r in node["parents"] if graph.get(r)["kind"]=="duty-review"]
                require(review["value"]["provider"]==value["provider"],"missing supplier")
                origin = review["kind"]
            changes.append(dict(after_trial=completed, kind=kind, provider=value["provider"],
                                target=value["target"], origin=origin,
                                candidates=len(options), first=options[0].get("kind", "segment")
                                if options else None))
        elif kind == "assembly":
            parts = {name: graph.get(ref)["kind"] for name, ref in value["parts"].items()}
            entry = dict(after_trial=completed, kind=kind, route=value["route"],
                         target=value["target"] or "all", parts=parts, proposal=None)
            changes.append(entry)
            assemblies[version(node)] = entry
        elif kind == "piece-use":
            ref, = assemblies.keys() & set(node["parents"])
            entry = assemblies[ref]
            # integrate can immediately trim an unused helper and return that
            # second trial. The original assembly is the first candidate.
            first, draft = drafts[entry["after_trial"]], drafts[completed-1]
            require(completed == value["proposal"] and draft["selected"] == value["selected"]
                    and value["installed"] == (draft["selected"] == completed)
                    and ref in graph.get(first["candidate"])["parents"], "assembly drift")
            entry.update(assembled=first["number"], proposal=completed, installed=value["installed"])
    require(completed == len(drafts), "missing retention")
    return pieces, changes


def observations(order, book, row):
    if not book:
        row.update(commissioned=None, pieces=None, decisions=None, contract=None,
                   lost_from_first=None, lost_from_any=None)
        return
    pieces, changes = decisions(book)
    drafts = book["attempts"]
    ever = set()
    for trial, draft in zip(row["trials"], drafts, strict=True):
        base = drafts[draft["base"]-1] if draft["base"] else None
        # The working source can differ from the incumbent used for admission.
        source = drafts[draft["material"]-1] if "material" in draft else base
        prior = source["sources"] if source else {}
        reused = sorted(k for k, ref in draft["sources"].items() if prior.get(k) == ref)
        before = set(base["trace"]["passed"]) if base else set()
        ids = draft["trace"]["passed"]
        require(branching.trace(order, draft["screen"]) == draft["trace"] and
                sorted(before - set(ids)) == draft["lost"], "public observation drift")
        trial.update(base=draft["base"], layout=bool(draft["units"]),
                     public_ids=ids, lost=draft["lost"], reused=reused)
        ever.update(ids)
    require(sum(len(t["reused"]) for t in row["trials"]) == row["resources"]["reused"],
            "source reuse drift")

    def contract(draft):
        view = draft["trace"]
        observed = sum(case["result"] != "unobserved" for case in view["conditions"])
        return dict(trial=draft["number"], layout=bool(view["calls"]), observed=observed,
                    passed=len(view["passed"]), verdict=draft["screen"]["verdict"],
                    issue=view["issue"][0][:100] if not observed and view["issue"] else None)

    retained = drafts[row["selected"]-1]
    final = set(retained["trace"]["passed"])
    row.update(commissioned=len(pieces), pieces=pieces, decisions=changes,
               contract=dict(first=contract(drafts[0]), last=contract(drafts[-1]),
                             retained=contract(retained)),
               lost_from_first=sorted(set(drafts[0]["trace"]["passed"]) - final),
               lost_from_any=sorted(ever - final))


def report(root):
    campaign = decode(read(root/"campaign.json"))
    results = decode(read(root/"results.json"))
    modes = campaign["modes"]
    sequence = schedule(modes, ["q1"])
    styles = {m[:-1] for m in modes}
    require("baseunit" in styles and {s+b for s in styles for b in "ab"} == set(modes)
            == results["archives"].keys() == results["arms"].keys(), "comparison coverage")
    arms, signatures, common = {}, {}, {}
    for mode in modes:
        size, _, seed = OPERATING[mode]
        path = root/(mode+".zip")
        require(size == "base" and digest(read(path)) == results["archives"][mode]
                and results["arms"][mode].keys() == {"q1"}, "archive coverage")
        record = results["arms"][mode]["q1"]
        with ZipFile(path) as archive:
            row, sig, pin, kind, obj = measure(root, archive, campaign["cohort"], mode, "q1", record)
        order, book, calls = receipts(root, mode, "q1")
        require(kind == "library" and obj["seed"] == seed and row["sequence"] == sequence[mode, "q1"]
                and common.setdefault("input", pin) == pin
                and common.setdefault("model", obj["installation"]) == obj["installation"]
                and common.setdefault("limits", obj["limits"]) == obj["limits"], "unmatched run")
        row.update(seed=seed, exam_ns=record["exam_ns"])
        row["resources"].update({k: record["usage"][k] for k in ("inference_ns", "test_ns")})
        for entry, call in zip(row["calls"], calls, strict=True):
            entry["elapsed_ns"] = call["elapsed_ns"]
        observations(order, book, row)
        arms[mode], signatures[mode] = row, sig

    def retained(row):
        return set(row["trials"][row["selected"]-1]["public_ids"])

    pairs = {}
    for mode, row in arms.items():
        control = "baseunit"+mode[-1]
        if mode == control:
            continue
        other = arms[control]
        require(row["seed"] == other["seed"], "unpaired seed")
        lost = sorted(retained(other)-retained(row)) if row["selected"] and other["selected"] else None
        pairs[mode] = dict(control=control, first=compare([signatures[control], signatures[mode]]),
                           lost_public_vs_control=lost,
                           delivery_delta=int(row["delivered"])-int(other["delivered"]))
    cases = [dict(name=a["name"], count=len(a["tests"])) for a in order["api"]]
    return dict(**common, public_cases=cases, arms=arms, pairs=pairs)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]))))
