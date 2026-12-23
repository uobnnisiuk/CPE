"""Replay only public E11 inference transcripts. Reject unsampled requests."""
from pathlib import Path
import sys

from audit_e6 import Transcript
from cpe.generative import plugins, runtime
from cpe.generative.llama import Local
from cpe.generative.verify import verify
from cpe.plant import Plant, audit, decode, read, require
from line_e11 import sources


def replay(prior, dest):
    dest.mkdir()
    plant = Plant(dest)
    for task, source in sources("screen"):
        src = prior/"runs"/task
        audit(src)
        history = map(decode, read(src/"events.jsonl").splitlines())
        calls = [r["details"] for r in history if r["event"] == "Inference"]
        require(all(r["state"] == "ok" for r in calls), "not a complete observation")
        model = Transcript(Local("q40").profile, calls)
        request = decode(read(source))["request"]
        summary = runtime.submit(plant, task, request, source, model, 71,
                                 selection=plugins.Selection(harness="clean"))
        path = plant.lookup(task)
        audit(path)
        used = summary["calls"]
        require(used+len(list(model.calls)) == len(calls), "call mismatch")
        if summary["status"] == "Delivered":
            verify(path, source, request)
        else:
            require(len(calls) == used, "unexamined failure")
        print(task, summary["status"], "used", used, "of", len(calls))


if __name__ == "__main__":
    replay(*map(Path, sys.argv[1:]))
