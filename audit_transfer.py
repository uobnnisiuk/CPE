"""Audit choices at the observed prefix. No claim about unexecuted downstream outcomes."""
from pathlib import Path
from zipfile import ZipFile
import sys

from cpe.plant import HERE, decode, encode, read, require, version
from cpe.studio import assembly, methods, session
from learn_methods import BASE, harvest
from study_freedom import summarize


def action(plan):
    return [plan["stages"], plan["view"]]


def point(order, ws, plan, edition):
    # No hindsight: reconstruct only the observations available at decision time.
    past = ws["history"][:plan["observations"]]
    streak = 0
    for entry in past:
        streak = streak+1 if entry["repeat"] else 0
    count = sum(x["operation"] == "draft" for x in past)
    before = session.Workspace(history=past, repeated=streak, versions=ws["versions"][:count])
    return assembly.decide(order, before, plan["state"]["phase"], edition, plan["left"], plan["planning"])


def inspect(order, material, calls, bank, prior, proposal):
    if not material:
        return []
    ws = material["workspace"]
    points = []
    for plan in ws["decisions"]:
        actual = point(order, ws, plan, bank)
        require(actual == dict(plan, notes=[]), "choice replay")
        cold = point(order, ws, plan, None)
        historical = point(order, ws, plan, prior)
        shadow = point(order, ws, plan, proposal)
        uses = [r for r in bank["cases"] if version(r) in plan["memory"]["cases"]]
        require(len(uses) == len(plan["memory"]["cases"]), "method provenance")
        at = 12-plan["left"]["calls"]
        observed = []
        for note in plan["notes"]:
            op = calls[at]
            require(op["node"] == note["role"], "stage correspondence")
            raw = op["response"]["text"].strip()
            require(version(raw) == note["digest"], "note origin")
            if note["anchor"]:
                anchor = note["anchor"]
                text = {"request":order["request"], **order["files"]}[anchor["file"]]
                start, quote = anchor["offset"], anchor["quote"]
                require(version(text) == anchor["digest"] and text[start:start+len(quote)] == quote,
                        "misattributed quote")
                if "alternative" in plan["stages"]:
                    next_prompt = calls[at+1]["message"]["text"]
                    require(anchor["file"]+" / "+quote in next_prompt and raw not in next_prompt, "second reader")
            observed.append(dict(node=note["role"], held=not note["name"], anchored=bool(note["anchor"])))
            at += 1
        if observed:
            prompt = calls[at]["message"]["text"]
            for note in plan["notes"]:
                if note["name"]:
                    require(ws["shelf"][note["name"]] in prompt, "lost contribution")
        points.append(dict(phase=plan["state"]["phase"], preceding_calls=12-plan["left"]["calls"],
                           selected=action(plan), enacted_readers=observed,
                           sources=sorted(set(r["era"] for r in uses)),
                           different_without_memory=action(cold)!=action(plan),
                           different_without_pilot=action(historical)!=action(plan),
                           different_if_retrained=action(shadow)!=action(plan)))
    return points


def report():
    root = Path("records/e57")
    comparison = summarize(root)
    bank = decode(read(HERE/methods.SLOT))
    require(bank == harvest(BASE), "method edition")
    prior = harvest(BASE[:-1])
    proposal = harvest((*BASE, "e57"))
    require(proposal["cases"][:len(bank["cases"])] == bank["cases"], "mutated history")
    delta = proposal["cases"][len(bank["cases"]):]
    trials = {}
    with ZipFile(root/"transfer.zip") as source:
        for key in comparison["orders"]:
            prefix = key+"/runs/job/"
            rows = [decode(x) for x in source.read(prefix+"events.jsonl").splitlines()]
            calls = [e["details"] for e in rows if e["event"] == "Inference"]
            order = decode(source.read(prefix+"g1.json"))["order"]
            data = decode(source.read(prefix+"g3.json"))["material"]
            trials[key] = inspect(order, data, calls, bank, prior, proposal)
    return dict(approved=version(bank), proposal=dict(status="unapproved", fingerprint=version(proposal),
                missing=proposal["missing"], added=delta), transfer=trials)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(report()))
