"""Read-only evidence replay. Replay with the approved reviewer, never an LLM."""
from pathlib import Path
from tempfile import TemporaryDirectory

from .plant import Plant, audit, decode, digest, read, require, version
from .generative.witness import Transcript
from .evidence.runtime import submit


def normalize(path):
    files = audit(path)
    summary, decision = [decode(read(path/(k+".json"))) for k in ("summary", "decision")]
    require(decision.pop("summary") == version(summary), "decision binding")
    trace = [decode(row) for row in read(path/"events.jsonl").splitlines()]
    ns = {"Inference": 0, "verify": 0, "properties": 0}
    for event in trace:
        kind, d = event["event"], event["details"]
        if event["sender"] == "XRI":
            elapsed = d.pop("elapsed_ns")
            require(type(elapsed) is int and elapsed > 0, "meter time")
            if kind in ns:
                ns[kind] += elapsed
        if kind in ("summary", "decision"):
            require(d.pop("sha256") == files[kind+".json"], "record binding")
        if kind == "outcome":
            require(d.pop("summary") == version(summary), "outcome binding")
    require(summary.pop("inference_ns") == ns["Inference"] and
            summary.pop("test_ns") == ns["verify"] + ns["properties"], "meter total")
    stable = {k: v for k, v in files.items() if k not in ("events.jsonl", "summary.json", "decision.json")}
    return version([trace, summary, decision, stable])


def verify(path, attachment, profile, **approval):
    manifest = audit(path)
    trace = [decode(row) for row in read(path/"events.jsonl").splitlines()]
    model = Transcript(profile, trace)
    with TemporaryDirectory() as tmp:
        plant = Plant(Path(tmp))
        result = submit(plant, path.name, attachment, model, **approval)
        require(not model.rows and normalize(path) == normalize(plant.lookup(path.name)), "execution drift")
    require(manifest == audit(path) and digest(read(attachment)) == result["attachment"], "changed evidence")
    return result
