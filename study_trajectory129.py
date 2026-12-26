"""Post hoc trajectories for first-use E100–128 pairs. No replay or new grades.

Roles are local to each comparison. Counts describe the archive only. A tool
receipt before a screen does not show which evidence informed the draft.
"""
from collections import Counter, defaultdict
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require
import study_history125 as history
import study_partial128 as partial


def cohort():
    old, recent = history.report(), partial.report()
    require(encode(old) == read(Path("records/e125/history.json")) and
            encode(recent) == read(Path("records/e128/overview.json")), "prior summaries")
    rows = old["first_orders"].copy()
    seen = {x["sha256"] for x in rows.values()}
    prior = {x["sha256"] for p in Path("examples").glob("e[0-9][0-9]*/manifest.json")
             if not p.parent.name[3:4].isdigit() for x in decode(read(p))["orders"]}
    for n in range(125, 129):
        source = Path(f"examples/e{n}")
        for key, sha, _ in history.orders(source, decode(read(source / "manifest.json"))):
            label = f"e{n}/{key}"
            ref = recent["orders"][label]
            require(sha == ref["sha256"] and (sha in seen or sha in prior) == (ref["group"] == "known"),
                    "repeat classification")
            if ref["group"] == "new":
                rows[label] = ref
                seen.add(sha)
    require(len(rows) == len(seen) == 41, "cohort")
    return rows


def trace(root, key, mode, record, trials, limit):
    job = key + "/runs/job/"
    with ZipFile(root / (mode + ".zip")) as z:
        raw = z.read(job + "g3.json")
        require(digest(raw) == decode(z.read(job + "manifest.json"))["g3.json"], "G3")
        material = decode(raw)["material"]
        events = [decode(line) for line in z.read(job + "events.jsonl").splitlines()]
    attempts = material["attempts"]
    grades = record["grades"]
    for draft, trial in zip(attempts, trials, strict=True):
        i, j = trial["step"], trial["selected"]
        require(i == draft["number"] and 1 <= j == draft["selected"] <= i and
                digest(draft["text"].encode()) == grades[f"trial{i}"]["product"] and
                trial["selected_pass"] == grades[f"trial{j}"]["passed"], "draft selection")
    require(material["current"] == attempts[trials[-1]["selected"]-1]["text"], "current")
    screens, tools = [], []
    for event in events:
        if event["event"] != "Tool":
            continue
        tool = event["details"]
        name, result = tool["device"], tool["result"]
        if name == "exercise/1":
            screens.append(result)
        elif name != "independent/1":
            # Keep repeated receipts and failed probes. No inferred successes.
            status = result.get("status", result.get("ok", result.get("observed", {}).get("status")))
            tools.append(dict(after_screen=len(screens), device=name, status=status))
    require(screens == [x["screen"] for x in attempts], "public feedback")
    losses = [t["step"] for prev, t in zip(trials, trials[1:])
              if prev["selected_pass"] and not t["selected_pass"]]
    stop = material.get("stop")
    if stop is not None:
        node, = [n["value"] for n in material["trial_graph"]["nodes"].values() if n["kind"] == "stop"]
        require(node == dict(reason=stop, attempts=len(trials), selected=trials[-1]["selected"]), "stop")
    return dict(public=[s["verdict"] for s in screens], first_errors=screens[0]["errors"],
                other_tools=tools, lost_at=losses,
                selected=[t["selected"] for t in trials], stop=stop, terminal=material["terminal"],
                call_limit=limit, calls=record["usage"]["calls"])


def report():
    pairs, rows = Counter(), {}
    by_screen, totals, stops = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    for label, ref in cohort().items():
        era, key = label.split("/")
        root, source = Path("records") / era, Path("examples") / era
        kind = decode(read(source / (key + ".json")))["kind"]
        results = decode(read(root / "results.json"))
        costs = decode(read(root / "comparison.json"))["orders"][key]
        curves = decode(read(root / "curve.json"))["arms"]
        axes = decode(read(root / "axes.json"))["products"] if kind == "argument" else None
        modes = decode(read(source / "manifest.json"))["modes"]
        # E121 openlab is the separate equipment comparison.
        require(modes == decode(read(root / "campaign.json"))["modes"] and
                (len(modes) == 2 or (era == "e121" and modes == ["openlab", "catalog", "modeling"])),
                "comparison")
        pair, checks = {}, []
        for role, mode in zip(("control", "proposal"), modes[-2:], strict=True):
            require(digest(read(root / (mode + ".zip"))) == results["archives"][mode], "archive")
            record, trials = results["arms"][mode][key], curves[mode][key]["trials"]
            check, run, _ = history.examine(root, key, ref["sha256"], mode, record, costs[mode],
                                            trials, axes)
            checks.append(check)
            first = check[2]
            qualified, sent = run["qualified"], run["delivered"]
            if "first" in ref:
                require(first["passed"] == ref["first"] and run == ref[role], "history")
            else:
                require(first["passed"] == ref["initial"] and qualified == ref[role + "_passes"]
                        and sent == ref[role + "_sent"], "overview")
            row = trace(root, key, mode, record, trials, check[0]["limits"]["calls"])
            row.update(mode=mode, qualified=qualified, delivered=sent)
            pair[role] = row
            stops[role][row["stop"] or "unrecorded"] += 1
            unknown = first["technical"]["verdict"] == "Inconclusive"
            failed = not first["passed"] and not unknown
            count = dict(runs=1, drafts=len(trials), single_draft=int(len(trials) == 1),
                         calls=run["calls"], tokens=run["tokens"], elapsed_ns=run["elapsed_ns"],
                         initial_pass=int(first["passed"]), initial_failure=int(failed),
                         initial_inconclusive=int(unknown),
                         retried_failure=int(failed and len(trials) > 1),
                         failed_once_agent_below_cap=int(failed and len(trials) == 1 and
                             row["stop"] == "agent" and row["calls"] < row["call_limit"]),
                         qualified_after_failure=int(failed and bool(qualified)),
                         delivered_after_failure=int(failed and sent),
                         ever_qualified=int(bool(qualified)), delivered=int(sent),
                         missed=int(bool(qualified) and not sent),
                         at_call_limit=int(row["calls"] == row["call_limit"]),
                         other_tool_runs=int(bool(row["other_tools"])))
            totals[role].update(count)
            by_screen[f"{kind}_{row['public'][0]}_{role}"].update(count)
        require(checks[0] == checks[1] and pair["control"]["public"][0] == pair["proposal"]["public"][0],
                "unmatched start")
        require(pair["control"]["first_errors"] == pair["proposal"]["first_errors"], "feedback")
        a, b = (v["delivered"] for v in pair.values())
        pairs["both" if a and b else "control_only" if a else "proposal_only" if b else "neither"] += 1
        rows[label] = dict(sha256=ref["sha256"], kind=kind, first=first["passed"],
                           first_technical=first["technical"]["verdict"], **pair)
    return dict(pairs=pairs, totals=totals, stops=stops, by_initial_screen=by_screen, orders=rows)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(report()))
