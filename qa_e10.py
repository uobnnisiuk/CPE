"""Replay two E9 generations and execute real E10 inspections with and without a law."""
import argparse
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from audit_e5 import accept, exposure
from audit_e6 import Transcript
from cpe.generative import llama, plugins, runtime, verify
from cpe.orders.runtime import unpack_product
from cpe.plant import Plant, audit, decode, digest, encode, read, require, save_new, version

ROOT = Path(__file__).resolve().parent
ORDER = ROOT/"examples/e9/final/harbor.json"
LAW = ROOT/"examples/e10/qa/harbor.json"
OUTPUT = ROOT/"records/e10/qa.json"
TRACE = "b41e3a14ccc7e537cf1e3bad7e04ebc9a94867ebf29e929a0300e9eef522100a"


def untimed(rows):
    return [{k: v for k, v in row.items() if k != "elapsed_ns"} for row in rows]


def replay(store, archive, arm, law):
    prefix = arm+"/runs/harbor/"
    old = {k[len(prefix):]: archive.read(k) for k in archive.namelist() if k.startswith(prefix)}
    score = decode(archive.read(arm+"/grade.json"))["harbor"]
    accept(old, score, False)
    require(score["delivered"] and score["accepted"] == (arm == "candidate")
            and score["false_accept"] == (arm == "standard"), "E9 independent verdict")
    profile = llama.approved(decode(old["objective.json"])["equipment"])
    stats = decode(old["summary.json"])
    request = decode(read(ORDER))["request"]
    require(stats["attachment"] == digest(read(ORDER)) and stats["profile"] == version(profile),
            "original inputs")
    events = list(map(decode, old["events.jsonl"].splitlines()))
    calls, tests = exposure(events, stats, {}, 71, profile=profile)
    model = Transcript(profile, calls)
    name = arm+("-strengthened" if law else "-original")
    summary = runtime.submit(store, name, request, ORDER, model, seed=71, arm="B",
                             selection=plugins.Selection(), assurance=law)
    path = store.lookup(name)
    manifest = audit(path)

    def get(key):
        return decode(read(path/(key+".json")))

    require(next(model.calls, None) is None and get("summary") == summary, "replay incomplete")
    fresh = list(map(decode, read(path/"events.jsonl").splitlines()))
    used, checked = exposure(fresh, summary, {}, 71, profile=profile)
    require(untimed(calls) == untimed(used) and untimed(tests[:-1]) == untimed(checked[:-1])
            and read(path/"first.py") == old["first.py"], "changed production or local inspection")
    g1, g2, g3, proof = (get(k) for k in ("g1", "g2", "g3", "evidence"))
    require(g1["inputs"]["order"] == stats["attachment"] and g2["g1"] == version(g1)
            and g3["g2"] == version(g2) and get("instance")["g2"] == version(g2)
            and proof["g1"] == version(g1) and proof["g3"] == version(g3), "graph binding")
    original = old["delivery.zip"]
    code = unpack_product(original, g3["artifacts"])["solution.py"]
    qa = checked[-1]
    if law:
        term = dict(contract="relations/1", approval=digest(read(law)), checks=qa["cases"], count=8)
        require(g1["inputs"]["assurance"] == term["approval"] and
                g1["ac"][-1] == g2["steps"]["qa"]["inspection"] == term, "approved law")
    else:
        require("assurance" not in g1["inputs"] and "inspection" not in g2["steps"]["qa"],
                "unexpected QA contract")
    require(qa["node"] == "qa" and qa["device"] == "isolated-api-v1"
            and qa["target"] == version(code) and qa["cases"] == proof["checks"]
            and qa["result"] == proof["result"] and proof["target"] == version(g3["artifacts"])
            and proof["package"] == digest(original)
            and proof["inspector"] == g1["inputs"]["generative/worker.py"], "inspection binding")
    delivered = law is None or score["accepted"]
    verdict, count = ("Pass", 8 if law else 4) if delivered else ("Fail", 5)
    require((qa["result"]["verdict"], qa["result"]["checked"]) == (verdict, count), "QA coverage")
    if delivered:
        require(summary["status"] == "Delivered" and read(path/"delivery.zip") == original
                and verify.verify(path, ORDER, request, assurance=law)["package"] == digest(original),
                "release mismatch")
    else:
        require(summary["status"] == "Blocked" and summary["reason"] == "QA denied" and
                {"gate.json", "permit.json", "delivery.zip"}.isdisjoint(manifest) and
                not any(e["event"] in ("ProductAccepted", "Permitted", "Delivered") for e in fresh),
                "failed inspection must block release")
    keys = ("g1.json", "g2.json", "g3.json", "evidence.json", "gate.json", "permit.json", "delivery.zip")
    return dict(status=summary["status"], reason=summary["reason"], result=qa["result"],
                planned_cases=8 if law else 4, checks=qa["cases"], package_tested=digest(original),
                archived_independent_pass=score["accepted"], inspections=summary["tools"],
                local_checked=[test["result"]["checked"] for test in checked[:-1]],
                replayed={k: summary[k] for k in ("calls", "input_tokens", "output_tokens", "repairs")},
                hashes={k: manifest.get(k) for k in keys})


def evaluate():
    raw = read(ROOT/"records/e9/traces.zip")
    require(digest(raw) == TRACE, "E9 archive changed")
    with TemporaryDirectory() as tmp, ZipFile(BytesIO(raw)) as archive:
        store = Plant(Path(tmp))
        runs = {}
        for arm in ("standard", "candidate"):
            base = replay(store, archive, arm, None)
            extended = replay(store, archive, arm, LAW)
            require(base["checks"] != extended["checks"] and
                    all(base["hashes"][k] != extended["hashes"][k] for k in ("g1.json", "g2.json")),
                    "unbound contract")
            runs[arm] = dict(original=base, strengthened=extended)
    return dict(generation="E9 transcript replay only", live_inferences=0,
                inspection="isolated execution, counts exclude post-release verification",
                original_archive=TRACE, attachment=digest(read(ORDER)), assurance=digest(read(LAW)), runs=runs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data = encode(evaluate())
    if args.write:
        OUTPUT.parent.mkdir(exist_ok=True)
        save_new(OUTPUT, data)
    require(read(OUTPUT) == data, "QA replay drift")
    print("PASS E9 replay, four CPE orders, old escape blocked and valid delivery unchanged")
