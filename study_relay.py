"""Offline E109/E110 comparison after replay. No production inputs or new grades.

A read is an action, a restore is a resubmission, and matching hashes show
byte equality only. None of these proves that a particular idea was learned.
"""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.instruments import compact
from cpe.studio.lineage import Lineage
from study_redesign import study
from study_workshop import ordered


def fingerprint(row):
    return version({k: v for k, v in row.items() if k != "elapsed_ns"})


def charges(calls, tools):
    # As in Meter.complete, a transport fault consumes the reservation.
    used = dict(calls=len(calls), tools=tools, input=0, output=0)
    for call in calls:
        if call["state"] == "ok":
            for k in ("input", "output"):
                used[k] += call["response"][k]
        elif call["state"] == "fault":
            used["input"] += call.get("count", 0)
            used["output"] += call.get("maximum", 0)
        else:
            require(call["state"] == "denied", "unknown call state")
    return used


def transfer_info(nodes, attempts, calls, tools, observations):
    branch = [t["number"] for t in attempts if t["plan"]["route"] == "side"]
    side = [c for c in calls if c["node"].startswith("side-")]
    main = [c for c in calls if not c["node"].startswith("side-")]
    transfers = [n["value"] for n in nodes if n["kind"] == "transfer"]
    require(len(transfers) <= 1, "ambiguous transfer")
    transfer, side_tools, fingerprints = None, 0, []
    if transfers:
        event = transfers[0]
        control = event["control"]
        side_tools = control["tools"]
        require(0 <= side_tools <= tools and control["versions"] == branch, "side accounting")
        require(all(control[k] == v for k, v in charges(side, side_tools).items()), "side meter")
        offset = attempts[0]["calls"]
        require(calls[offset:offset+len(side)] == side, "unexpected branch schedule")
        begin = attempts[0]["tools"]
        fingerprints = [fingerprint(t) for t in observations[begin:begin+side_tools]]
        require(len(fingerprints) == side_tools, "missing branch observation")
        later = calls[offset+len(side):]

        def shown(text):
            return [c["number"] for c in later
                    if text and text.replace("<|", "< |") in c["message"]["text"]]

        packet = event["packet"]
        header = compact(control)
        transfer = dict(control=control, returned=event["returned"],
                        available=event["available"], cut=event["cut"],
                        control_chars=len(header), control_utf8_bytes=len(header.encode()),
                        control_in_calls=shown(header),
                        packet_sha256=digest(packet.encode()), chars=len(packet),
                        utf8_bytes=len(packet.encode()), packet_in_calls=shown(packet))
    elif side or branch:
        # Aborted before the transfer was committed. Tool attribution is unknown.
        side_tools = None
    return dict(transfer=transfer, side=charges(side, side_tools),
                main=charges(main, tools-side_tools if side_tools is not None else None),
                side_complete=bool(side) and all(c["state"] == "ok" for c in side),
                side_events=[fingerprint(c) for c in side], side_tools=fingerprints,
                side_responses=[version(c["response"]) if c.get("response") else None for c in side])


def receipt(z, mode, key, grade, curve):
    prefix = key + "/runs/job/"
    seal = z.read(prefix + "manifest.json")
    require(digest(seal) == grade["manifest"], "manifest")
    manifest = decode(seal)

    def document(name):
        data = z.read(prefix + name)
        require(digest(data) == manifest[name], "ledger binding")
        return data

    objective = decode(document("objective.json"))
    require(objective.pop("mode") == mode, "wrong mode")
    order = digest(z.read(key+"/input.json"))
    material = decode(document("g3.json"))["material"] or {}
    events = list(map(decode, document("events.jsonl").splitlines()))
    calls = [e["details"] for e in events if e["event"] == "Inference"]
    observations = [e["details"] for e in events if e["event"] == "Tool"]
    usage = grade["usage"]
    totals = charges(calls, usage["tools"])
    require(totals == dict(calls=usage["calls"], tools=usage["tools"],
                           input=usage["input_tokens"], output=usage["output_tokens"]), "cost")
    attempts = material.get("attempts", [])
    nodes = list(ordered(Lineage(**material["trial_graph"]))) if material else []
    row = transfer_info(nodes, attempts, calls, usage["tools"], observations)
    actions = [n["value"]["action"] if n["value"] else "invalid"
               for n in nodes if n["kind"] == "action"]
    first = calls[0] if calls and calls[0]["state"] == "ok" else None
    grades = grade["grades"]
    selected = attempts[-1]["selected"] if attempts else None
    initial = grades.get("first", {})
    final = grades.get("current", {})
    trials = curve.get("trials", [])
    qualified = [t["step"] for t in trials if t["passed"]]
    restorations = list(zip([int(a[9:]) for a in actions if a.startswith("restore:v")],
                            [i["number"] for i in attempts if i["plan"]["route"] == "restore"],
                            strict=True))
    row.update(order=order, objective=version(objective),
               initial_call=fingerprint(first) if first else None,
               initial_product=initial.get("product"), initial=initial.get("passed"),
               versions=len(attempts), qualified=qualified,
               first_qualified=qualified[0] if qualified else None,
               selected=selected, product=final.get("product"), passed=final.get("passed"),
               shipped=bool(grade["file"]), wall_ns=grade["elapsed_ns"], total=totals,
               stop=material.get("stop", usage["reason"]), actions=actions, branches=[])
    require(not row["shipped"] or selected in qualified, "unqualified release")
    for item, t in zip(attempts, trials, strict=True):
        if item["plan"]["route"] != "side":
            continue
        n = item["number"]
        sha = digest(item["text"].encode())
        require(t["step"] == n and sha == grades["trial"+str(n)]["product"], "branch version")
        copied = [v for old, v in restorations if old == n]
        require(all(grades["trial"+str(v)]["product"] == sha for v in copied), "restore drift")
        row["branches"].append(dict(number=n, product=sha, passed=t["passed"],
            public=item["screen"]["verdict"], read=actions.count(f"read:v{n}"),
            restore=len(copied), restored_as=copied, selected_restore=selected in copied,
            exact_final=sha == row["product"], exact_released=sha == row["product"] and row["shipped"],
            duplicate_of=[a["number"] for a in attempts[:n-1] if a["text"] == item["text"]]))
    return row


def cohort(era, modes):
    root = Path("records") / era
    records = decode(read(root/"results.json"))
    curves = study(root)  # verifies archives, receipts and per-candidate grade bindings
    require(encode(curves) == read(root/"curve.json"), "curve drift")
    require(set(modes) == records["arms"].keys(), "cohort")
    rows = {}
    for mode in modes:
        with ZipFile(root/(mode+".zip")) as z:
            rows[mode] = {k: receipt(z, mode, k, g, curves["arms"][mode][k])
                          for k, g in records["arms"][mode].items()}
    return rows, records["criteria"]


def compare(arms, same_criteria):
    def same(key):
        values = [v[key] for v in arms.values()]
        return None not in values and len(set(values)) == 1

    setup = same_criteria and same("order") and same("objective")
    first = setup and same("initial_call") and same("initial_product")
    a, b = arms["relay"], arms["fullview"]
    complete = all(r["side_complete"] and r["transfer"] for r in (a, b))
    products = [[t["product"] for t in r["branches"]] for r in (a, b)]
    events = a["side_events"] == b["side_events"] if complete else None
    responses = a["side_responses"] == b["side_responses"] if complete else None
    tools = a["side_tools"] == b["side_tools"] if complete else None
    controls = a["transfer"]["control"] == b["transfer"]["control"] if complete else None
    candidates = products[0] == products[1] if complete and all(products) else None
    return dict(same_setup=setup, same_first=first, same_initial_grade=same("initial"),
                same_side_events=events, same_side_responses=responses,
                same_side_candidates=candidates, same_side_tools=tools, same_control=controls,
                matched_side=bool(first and events and tools and controls and candidates), arms=arms)


def report():
    original, pins = cohort("e109", ("openlab", "relay"))
    follow, other = cohort("e110", ("fullview",))
    modes = {**original, **follow}
    keys = original["openlab"].keys()
    require(all(r.keys() == keys for r in modes.values()), "unmatched order keys")
    orders = {k: compare({m: r[k] for m, r in modes.items()}, pins == other) for k in keys}
    totals = {}
    for mode, rows in modes.items():
        counts = Counter()
        for row in rows.values():
            counts.update(row["total"])
            counts.update(orders=1, initial=int(row["initial"] is True), wall_ns=row["wall_ns"],
                          any_qualified=int(bool(row["qualified"])), shipped=int(row["shipped"]))
        totals[mode] = counts
    return dict(orders=orders, totals=totals, same_criteria=pins == other)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(report()))
