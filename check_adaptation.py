"""Read E53 after studio_evidence.check. Verify use and scope, never grade a product."""
from collections import Counter
import json
from pathlib import Path
from zipfile import ZipFile

from check_handoff import intervention, job
from cpe.plant import digest, require, version
from cpe.studio.instruments import compact
from study_freedom import prefix, summarize


def follow(order, calls, data, events):
    ws = data["workspace"]
    rows = ws["findings"]
    observed = [e["details"]["result"] for e in events
                if e["event"] == "Tool" and e["details"]["device"] == "lab/1"]
    require(len(observed) == len(rows), "observation count")
    for row, raw in zip(rows, observed):
        require(row["raw"] == version(raw) and row["status"] == raw["status"]
                and row["claim"] == "unverified", "wrong scope")
        if row["scope"] in ("uncontrolled", "unavailable"):
            require(row["visible"] == {}, "ungrounded result")
        else:
            require(row["visible"]["input"] == row["input"] and row["visible"]["observed"] == raw,
                    "incomplete source")
    stages = [c["node"] for c in calls]
    result = dict(scopes=[r["scope"] for r in rows], handoff=intervention(order, calls),
                  diagnostic=None, stop=data["terminal"])
    if "audit" not in stages:
        return result
    idx = stages.index("audit")
    review = data["challenge"]
    parent = next(ws["shelf"][v["name"]] for v in ws["versions"] if v["digest"] == review["parent"])
    require(stages[idx+1] == "consider" and parent in calls[idx]["message"]["text"], "wrong audit")
    advice = calls[idx+1]["message"]["text"]
    packet = review["packet"]
    require(parent in advice and order["request"] in advice and compact(packet) in advice, "packet transfer")
    ref = packet["requirement"]
    if ref:
        text = ref["text"]
        require(len(text) >= 6 and order["request"].startswith(text, ref["offset"])
                and version(order["request"]) == ref["request"], "wrong anchor")
        require(rows and rows[-1]["input"] == review["plan"]["input"]
                and rows[-1]["op"] == review["plan"]["op"], "wrong check")
    measured = packet["observation"]
    if measured:
        require(ref and rows[-1]["scope"] == packet["scope"]
                and measured["input"] == rows[-1]["input"], "misbound result")
        raw = observed[-1]
        if rows[-1]["op"] == "search":
            raw = dict(status=raw["status"], passages=raw["passages"][:2], found=len(raw["passages"]))
        if rows[-1]["op"] == "test":
            require(rows[-1]["target"] == review["parent"] == raw["source"], "wrong tested version")
        require(measured["observed"] == raw, "projection")
    choice = review["decision"]
    executed = idx+2 < len(calls)
    if executed:
        rewrite = calls[idx+2]["message"]["text"]
        require(choice and choice["action"] in ("PATCH","RETHINK") and stages[idx+2] == "resolve"
                and choice["instruction"] in rewrite, "edit transfer")
    result["diagnostic"] = dict(method=review["technique"]["method"], quote=ref and ref["text"],
                                op=review["plan"] and review["plan"]["op"], executed=bool(ref),
                                scope=packet.get("scope"), decision=choice and choice["action"],
                                edit_requested=executed, changed_since_review=parent != data["current"],
                                extra_calls=Counter(stages[idx:]),
                                input=sum(c["response"]["input"] for c in calls[idx:]),
                                output=sum(c["response"]["output"] for c in calls[idx:]),
                                elapsed_ns=sum(c["elapsed_ns"] for c in calls[idx:]))
    return result


def report():
    root = Path("records/e53")
    study = summarize(root)
    modes = ["wide","recast","adaptive"]
    out = {}
    with ZipFile(root/"adaptive.zip") as z:
        for k, rows in study["orders"].items():
            attempts = [job("e53", m, k) for m in modes]
            order, calls, data = attempts[-1]
            require(all(q == order for q, _, _ in attempts), k)
            traces = [[c.get("response") for c in cs] for _, cs, _ in attempts]
            archive = k+"/runs/job/"
            events = [json.loads(line) for line in z.read(archive+"events.jsonl").splitlines()]
            details = follow(order, calls, data, events) if data else None
            out[k] = dict(attachment=digest(z.read(k+"/input.json")),
                          prefix_vs_free=prefix(traces[0], traces[-1], "seed", "prompt", "input", "text"),
                          proposal=details,
                          public={m:[v["check"]["verdict"] for v in a["workspace"]["versions"]] if a else []
                                  for m, (_, _, a) in zip(modes, attempts)},
                          deliveries=[m for m in modes if rows[m]["delivered"]])
    return out


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
