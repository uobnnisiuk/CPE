"""Re-grade every sealed attempt against the versioned order without loading CPE.

Run the producer replay separately at each tag. Here the reference evaluator
receives only the declared task and a proposed product, never internal states.
"""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

from grade_playbook import evaluate, pin


ROOT = Path(__file__).resolve().parent
CAMPAIGNS = {
    "41": ["agent", "adaptive"],
    "42-dev": ["causal"], "42": ["agent", "causal"],
    "43-dev": ["intent"], "43": ["agent", "intent"],
    "44-dev": ["conflict"], "44": ["intent", "conflict"],
}


def digest(raw):
    return sha256(raw).hexdigest()


def check(ok, field):
    if not ok:
        raise ValueError(field)


def assess(raw, files):
    doc = json.loads(raw)
    seal = json.loads(files["manifest.json"])
    check({k: digest(v) for k, v in files.items() if k != "manifest.json"} == seal, "ledger hash")
    data = {k[:-5]: json.loads(v) for k, v in files.items() if k.endswith(".json")}
    g1, g2, g3 = (data[k] for k in ("g1", "g2", "g3"))
    check(g1["order"] == doc and g1["inputs"]["order"] == digest(raw)
          and g1["parent"] == seal["objective.json"] and g2["g1"] == seal["g1.json"]
          and g3["g2"] == data["instance"]["g2"] == seal["g2.json"], "order identity")
    trials = []
    parent = None
    for plan, observed, state in zip(g2["versions"], g3["attempts"], data["instance"]["attempts"], strict=True):
        steps = plan["proposed"]
        check(plan["parent"] == parent and pin(plan) == observed["graph"] == state["ref"]
              and pin(steps) == observed["proposed"], "lineage")
        parent = pin(plan)
        candidate = dict(contract="policy/1", order=pin(doc), prep=steps["prep"],
                         branches={k: row for k, row in steps.items() if k != "prep"})
        ok = evaluate(doc, candidate)
        trials.append(ok)
        check(ok == all(v == "Accepted" for v in state["states"].values()), "state disagreement")
    actual = data["summary"]
    released = actual["status"] == "Delivered"
    check(1 <= len(trials) == actual["attempts"] <= 3 and not any(trials[:-1]), "attempts")
    check(actual["calls"] <= 6 and actual["tools"] <= 10 and actual["output_tokens"] <= 1800
          and actual["input_tokens"]+actual["output_tokens"] <= 10000, "resource limit")
    check(released == trials[-1] and actual["first"] == trials[0], "outcome")
    if released:
        product = seal["policy.json"]
        check(data["policy"] == candidate and g3["product"] == product and evaluate(doc, data["policy"]),
              "independent grade")
        check(data["evidence"] == dict(product=product, g1=seal["g1.json"], g3=seal["g3.json"],
              inspector=g1["inputs"]["playbook/inspector.py"],
              result=dict(errors=[], verdict="Pass", checked=len(doc["cases"])))
              and data["gate"] == dict(evidence=seal["evidence.json"], target=product)
              and data["permit"] == dict(gate=seal["gate.json"], product=product), "release chain")
    else:
        check(not set(data).intersection({"gate", "permit", "policy"}), "leak")
    return trials


def report():
    table = {}
    for cohort, expected in CAMPAIGNS.items():
        version = "e"+cohort.split("-")[0]
        source = ROOT/"examples"/("e"+cohort)
        root = ROOT/"records"/version
        output = root/"exploration" if cohort.endswith("-dev") else root
        summary = json.loads((output/"summary.json").read_bytes())
        manifest = (source/"manifest.json").read_bytes()
        check(summary["cohort"] == digest(manifest) and summary["modes"] == expected
              and set(summary["arms"]) == set(expected), "campaign")
        tasks = json.loads(manifest)["orders"]
        for mode in expected:
            arm = summary["arms"][mode]
            archive = (output/(mode+".zip")).read_bytes()
            check(digest(archive) == arm["archive"], "archive")
            rows = {}
            with ZipFile(BytesIO(archive)) as z:
                for task in tasks:
                    key = task["key"]
                    order = (source/(key+".json")).read_bytes()
                    check(digest(order) == task["sha256"] and order == z.read(key+"/input.json"), "source")
                    prefix = key+"/runs/job/"
                    files = {name[len(prefix):]: z.read(name) for name in z.namelist() if name.startswith(prefix)}
                    trials = rows[key] = assess(order, files)
                    row = arm["orders"][key]
                    check(row["accepted"] == trials[-1] and row["first"] == trials[0]
                          and row["product"] == (digest(files["policy.json"]) if trials[-1] else None),
                          "published verdict")
                    if trials[-1] and version in ("e43", "e44"):
                        check((root/"products"/(key+".json")).read_bytes() == files["policy.json"], "copy")
            check(arm["orders"].keys() == rows.keys()
                  and sum(v[-1] for v in rows.values()) == arm["totals"]["accepted"], "campaign totals")
            table[cohort+"/"+mode] = rows
    pilot = ROOT/"records/e41/pilot"
    table["41-smoke/adaptive"] = dict(talk=assess((pilot/"input.json").read_bytes(),
                                           {p.name: p.read_bytes() for p in (pilot/"runs/job").iterdir()}))
    all_trials = [trials for group in table.values() for trials in group.values()]
    return dict(paired_and_exploratory_attempts=table, runs_including_smoke=len(all_trials),
                versions_checked=sum(map(len, all_trials)), permits_checked=sum(t[-1] for t in all_trials))


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))
