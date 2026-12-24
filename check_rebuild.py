"""Matched pre-edit histories and observed exposure. Never feed grades to production."""
import json
from pathlib import Path

from check_handoff import job
from cpe.plant import require, version
from cpe.studio import handoff, session
from study_freedom import summarize


def compare(key, left, right):
    modes = ["prospective","rebuild"]
    pair = [job(e, m, key) for e, m in zip((left,right), modes)]
    order = pair[0][0]
    require(order == pair[1][0], "order drift")
    pins = [json.loads(Path("records",e,"results.json").read_bytes())["criteria"] for e in (left,right)]
    exam = key+(".exam.json" if order["kind"] == "maintenance" else ".exam.md")
    require(pins[0][exam] == pins[1][exam], "criteria drift")
    traces = [[(c["node"], c["message"], c["seed"], c.get("maximum"), c.get("response"))
               for c in calls] for _, calls, _ in pair]
    common = 0
    for x, y in zip(*traces):
        if x != y:
            break
        common += 1
    result = dict(baseline=left, trial=right, identical_calls=common,
                  calls=list(map(len,traces)), exposed=False, arms={})
    for (o, calls, material), mode in zip(pair, modes):
        arm = result["arms"][mode] = {}
        if material is None:
            continue
        review = material["challenge"]
        route = (review or {}).get("decision") or {}
        arm.update(first=version(material["first"]), current=version(material["current"]),
                   route=route.get("action"), stop=material["terminal"])
        if route.get("action") == "PATCH":
            i = next(i for i,c in enumerate(calls) if c["node"] == "consider")+1
            require(calls[i]["node"] == "resolve", "unexecuted revision")
            note = route["instruction"]
            writer = calls[i]["message"]
            require(note in writer["text"] and o["request"] in writer["text"] and
                    all(s in writer["text"] for s in o["files"].values()), "input loss")
            if mode == "rebuild":
                require(writer == handoff.rebuild(o, session.brief, note), "wrong writing context")
            ws = material["workspace"]
            parent = next(ws["shelf"][v["name"]] for v in ws["versions"] if v["digest"] == review["parent"])
            response = calls[i]["response"]
            arm.update(writer_call=i+1, parent=review["parent"], instruction=version(note),
                       previous_text_present=parent.strip() in writer["text"], seed=calls[i]["seed"],
                       input=response["input"], output=response["output"], edit_ns=calls[i]["elapsed_ns"])
    a,b = result["arms"].values()
    if "writer_call" in a and "writer_call" in b:
        result["exposed"] = (a["writer_call"] == b["writer_call"] == common+1
                             and all(a[k] == b[k] for k in ("first","parent","instruction","seed"))
                             and traces[0][common][1] != traces[1][common][1])
    result["unchanged_history"] = traces[0] == traces[1]
    return result


def study():
    summary = {e:summarize(Path("records",e)) for e in ("e54","e54x","e55","e55x")}
    rows = {}
    for key, old, new in [("patch","e54x","e55x"), ("brief","e54","e55x"), ("reply","e55","e55")]:
        result = compare(key, old, new)
        for mode, group in zip(["prospective","rebuild"], [old,new]):
            delivery = summary[group]["orders"][key][mode]
            result["arms"][mode]["delivered"] = delivery["delivered"]
        rows[key] = result
    return rows


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, sort_keys=True))
