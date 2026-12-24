"""Offline audit of public E50, E51 and E51x workspace histories.

Count each arm/order once. History counts include notes and drafts. Tool
counts and repeat comparisons exclude them and technical checks. Compare
raw prediction text and whole response objects within a run. A response can
change because it quotes a new prediction. The literal screen only recognizes
a single return of an AST constant. Other programs may also ignore evidence.
No archived code is run. Outcomes are recorded decisions, without regrading.
"""
import ast
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

from cpe.plant import digest, version
from cpe.studio.findings import method
from study_freedom import require, run


def literal_return(source):
    try:
        body = ast.parse(source).body
    except SyntaxError:
        return False
    match body:
        case [ast.FunctionDef(name="trial", body=[ast.Return(value=ast.Constant())])]:
            return True
    return False


def observations(order, history):
    first, previous = {}, {}
    source = version(order["files"].get("module.py"))
    for entry in history:
        op, plan = entry["operation"], entry["detail"]
        if op == "draft":
            source = plan  # workspace records the digest of the saved draft
            continue
        if op in ("note", "reject"):
            continue
        require(op == plan["op"] and op in ("experiment", "test"), op)
        response = entry["observation"]
        target = source if op == "test" else version(order)
        key = method(op, plan["input"], target)
        pair = (plan["prediction"], response)
        repeat = key in first
        initial = first.setdefault(key, pair)
        last = previous.get(key, pair)
        previous[key] = pair
        available = response["status"].startswith(("prediction ", "observed"))
        yield dict(op=op, status=response["status"], available=available,
                   literal=available and op == "experiment" and literal_return(plan["input"]),
                   repeat=repeat, logged=entry["repeat"],
                   prediction_vs_first=initial[0] != pair[0], response_vs_first=initial[1] != pair[1],
                   prediction_vs_last=last[0] != pair[0], response_vs_last=last[1] != pair[1])


def runs(root):
    campaign = json.loads((root / "campaign.json").read_bytes())
    results = json.loads((root / "results.json").read_bytes())
    arms = results["arms"]
    require(set(campaign["modes"]) == arms.keys() == results["archives"].keys(), root)
    for mode, rows in arms.items():
        raw = (root / (mode + ".zip")).read_bytes()
        require(digest(raw) == results["archives"][mode]
                and rows.keys() == arms[campaign["modes"][0]].keys(), mode)
        with ZipFile(BytesIO(raw)) as archive:
            for key, receipt in rows.items():
                row, _, attachment = run(archive, campaign["cohort"], mode, key, receipt)
                data = archive.read(key + "/input.json")
                require(digest(data) == attachment, key)
                material = json.loads(archive.read(key + "/runs/job/g3.json"))["material"]
                ws = (material or {}).get("workspace")
                history = ws["history"] if ws else []
                yield dict(workspace=ws is not None, entries=len(history), outcome=row["terminal"],
                           history_repeats=row["workspace_repeats"], tools=list(observations(json.loads(data), history)))


def summarize(rows):
    workspaces = [r for r in rows if r["workspace"]]
    tools = [t for r in workspaces for t in r["tools"]]
    repeats = [t for t in tools if t["repeat"]]
    missed = [t for t in repeats if not t["logged"]]

    def changes(group):
        return {field: sum(t[field] for t in group) for field in
                ("prediction_vs_first", "response_vs_first", "prediction_vs_last", "response_vs_last")}

    return dict(runs=len(rows), workspace_runs=len(workspaces),
                workspace_outcomes=Counter(r["outcome"] for r in workspaces),
                history_entries=sum(r["entries"] for r in workspaces),
                history_repeats=sum(r["history_repeats"] for r in workspaces),
                runs_with_tools=sum(bool(r["tools"]) for r in workspaces),
                tools=len(tools), operations=Counter(t["op"] for t in tools),
                statuses=Counter(t["status"] for t in tools),
                unavailable=sum(not t["available"] for t in tools),
                experiments_with_result=sum(t["available"] and t["op"] == "experiment" for t in tools),
                literal_returns=sum(t["literal"] for t in tools),
                literal_matches=sum(t["literal"] and t["status"].startswith("prediction matched") for t in tools),
                literal_run_outcomes=Counter(r["outcome"] for r in workspaces if any(t["literal"] for t in r["tools"])),
                logged_repeats=sum(t["logged"] for t in tools),
                method_repeats=len(repeats), repeat_changes=changes(repeats),
                unlogged_repeats=len(missed), unlogged_changes=changes(missed))


def audit(root):
    groups = {era: list(runs(root / "records" / era)) for era in ("e50", "e51", "e51x")}
    return dict(trials={era: summarize(rows) for era, rows in groups.items()},
                total=summarize([r for rows in groups.values() for r in rows]))


if __name__ == "__main__":
    print(json.dumps(audit(Path(__file__).resolve().parent), indent=2, sort_keys=True))
