"""Private one-shot measurement, using the original remaining budget. No dispatch."""
from pathlib import Path
import sys
import time

from checkpoint_e7 import checkpoint
from direct_e5 import BenchGuard
from results_e7 import delta, observations
from cpe.generative import portfolio, workflow
from cpe.generative.equipment import Meter
from cpe.generative.llama import Local
from cpe.generative.runtime import Inputs
from cpe.plant import Ledger, Plant, audit, encode, require, save_new, version


def main(folder, attachment, root):
    seed, request, spec, stages, spent, _ = checkpoint(folder, attachment)
    source, observed = stages[-1]
    root.mkdir()
    db = Ledger(Plant(root), "direct")
    guard = BenchGuard(db, Inputs(attachment))
    guard.calls = spent["calls"] + spent["tools"]
    with Local() as model:
        meter = Meter(guard, model, seed, "e5", True)
        meter.totals.update(spent)
        start = time.monotonic_ns()
        guard.deadline = start/1e9+50
        base = workflow.context(request, [spec], "", "", None, "bound-v2")
        prompt = portfolio.revision(base, spec, source, observed)
        db.send("control", "L1", "L1", "Repair", basis=version(source), diagnostic=version(observed))
        text = meter.complete("L1", spec["name"], dict(prompt, temperature=0.35), 520)
        code = workflow.extract(prompt["start"]+text, "")
        require(len(code.encode()) <= 24000 and "<|" not in code, "invalid action")
        save_new(db.path/"candidate.py", code.encode())
        test = meter.test(spec["name"], workflow.join([code]), [spec])
        guard.check()
        row = dict(before=spent, same_source=source == code, outcome=test["verdict"],
                   elapsed_ns=time.monotonic_ns()-start,
                   **delta(observations(observed, spec), observations(test, spec)),
                   **{k: meter.totals[k]-spent[k] for k in ("calls","tools","input_tokens","output_tokens")})
    ref = db.put("L3", "summary", row)
    db.put("L4", "decision", dict(summary=ref, next="MeasureOnly"))
    db.seal()
    audit(db.path)
    print(encode(row).decode(), end="")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
