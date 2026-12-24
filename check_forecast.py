"""After studio_evidence.check, trace the two blinded views and each observation."""
import json
from pathlib import Path
from zipfile import ZipFile

from check_handoff import job
from cpe.plant import require, version
from cpe.studio import experience, forecast, instruments as io
from study_freedom import prefix, summarize


def identify(era, key, previous, old_mode):
    mode = "prospective"
    order, calls, material = job(era, mode, key)
    old, baseline, other = job(previous, old_mode, key)
    require(order == old, "input mismatch")
    scripts = [[c.get("response") for c in logs] for logs in (baseline, calls)]
    result = dict(against=previous+"/"+old_mode,
                  common_calls=prefix(*scripts, "seed", "prompt", "input", "text"),
                  same_first=bool(material and other and material["first"] == other["first"]),
                  inspection=None)
    if not material or not material["challenge"]:
        return result
    record = material["challenge"]
    plan, packet = record["plan"], record["packet"]
    workspace = material["workspace"]
    stage = next(i for i, c in enumerate(calls) if c["node"] == "forecast")
    prediction, decision = calls[stage:stage+2]
    card = experience.recall(order["kind"] == io.CODE)
    require(record["method"] == card and prediction["message"] == forecast.request(order, card)
            and forecast.proposal(prediction["response"]["text"], order) == plan, "unbound forecast")
    parent = next(workspace["shelf"][v["name"]] for v in workspace["versions"]
                  if v["digest"] == record["parent"])
    require(decision["node"] == "consider" and parent in decision["message"]["text"]
            and io.compact(packet) in decision["message"]["text"], "decision inputs")

    with ZipFile(Path("records", era, mode+".zip")) as z:
        events = [json.loads(r) for r in z.read(key+"/runs/job/events.jsonl").splitlines()]
    positions = {e["details"]["node"]:i for i,e in enumerate(events)
                 if e["event"] == "Inference" and e["details"]["node"] in ("forecast","consider")}
    between = events[positions["forecast"]+1:positions["consider"]]
    tools = [e["details"] for e in between if e["event"] == "Tool"]
    checks = []
    expected = 0 if not plan else 2 if plan["op"] == "test" else 1
    require(len(tools) == len(record["comparisons"]) == expected, "observation sequence")
    for identity, event in zip(record["comparisons"], tools):
        finding = workspace["findings"][identity["index"]]
        raw = event["result"]
        require(event["device"] == "lab/1" and version(raw) == identity["raw"] == finding["raw"]
                and finding["input"] == plan["input"] and finding["claim"] == "unverified", "evidence")
        if expected == 2:
            seq = json.loads(plan["input"])
            require(all(seq != case["args"][0] for case in order["examples"]), "replayed incident")
            source = parent if identity["label"] == "candidate" else order["files"]["module.py"]
            require(version(source) == identity["target"] == finding["target"]
                    and not raw["status"].startswith("prediction "), "wrong subject or oracle")
        checks.append(dict(binding=identity["label"], status=raw["status"], scope=finding["scope"]))
    change = record["decision"]
    same_expression = None
    if plan and plan["op"] == "compare":
        left, right = plan["input"].split("=")
        same_expression = left.split() == right.split()
    result["inspection"] = dict(verified_reader_inputs=True, method=card["method"],
                                 identical_expressions=same_expression,
                                 op=plan and plan["op"], observed=checks,
                                 supplied=[item["version"] for item in packet["measured"]],
                                 decision=change and change["action"],
                                 changed=parent != material["current"], stop=material["terminal"],
                                 stages=[c["node"] for c in calls[stage:]],
                                 inputs=sum(c["response"]["input"] for c in calls[stage:]),
                                 outputs=sum(c["response"]["output"] for c in calls[stage:]),
                                 model_ns=sum(c["elapsed_ns"] for c in calls[stage:]))
    return result


def checks():
    summary = {}
    for era, previous, old_mode in [("e54x", "e53", "adaptive"), ("e54", "e54", "wide")]:
        root = Path("records", era)
        orders = summarize(root)["orders"]
        pins = json.loads((root/"results.json").read_bytes())["criteria"]
        require(pins == json.loads(Path("records", previous, "results.json").read_bytes())["criteria"],
                "acceptance changed")
        summary[era] = {key:identify(era, key, previous, old_mode) for key in orders}
    return summary


if __name__ == "__main__":
    print(json.dumps(checks(), indent=2, sort_keys=True))
