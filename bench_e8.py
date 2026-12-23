"""DSPy outside production. Keep its proposed artifact in an evaluation-only directory."""
from pathlib import Path
import sys
import time

from cpe.generative import planning, portfolio, rollouts, workflow
from cpe.generative.equipment import Meter, LIMITS, passes
from cpe.generative.llama import Local
from cpe.generative.runtime import Inputs
from cpe.orders.runtime import package
from cpe.plant import (Guard, Halt, Ledger, Plant, audit, decode, encode, read,
                       require, save_new, version)


def bench(store, model, src, name, mode, seed=71):
    start = time.monotonic_ns()
    db = Ledger(store, name)
    guard = Guard(db, Inputs(src))
    guard.deadline = start/1e9+LIMITS["seconds"]
    meter = Meter(guard, model, seed, "e5", True)
    order = decode(guard.pins.raw["order"])
    request = order["request"]
    spec, = planning.intake(order, request).values()
    msg = workflow.context(request, [spec], "", "", None, "bound-v2")
    codes, tests, scores = [], [], []
    batch = portfolio.batch(mode)
    temperatures = portfolio.TEMPERATURES
    status, reason = "Exhausted", "no qualifying candidate"

    def generate(index, temperature, prompt=msg):
        require(index == len(codes) < 3 and temperature == temperatures[index], "bench authority")
        return meter.complete("L1", spec["name"], dict(prompt, temperature=temperature), 520)

    def inspect(index, response):
        require(index == len(tests), "test order")
        code = workflow.extract(msg["start"]+response, "")
        candidate = workflow.join([code])
        require(len(candidate.encode()) <= 24000 and "<|" not in candidate, "invalid action")
        codes.append(code)
        save_new(db.path/f"trial-{index+1}.py", code.encode())
        test = meter.test(spec["name"], candidate, [spec])
        tests.append(test)
        value = portfolio.score(test, spec)
        scores.append(value)
        return value

    try:
        winner, rewards = rollouts.best(msg["text"], temperatures[:batch], generate, inspect)
        require(rewards == scores, "library scores")
        db.send("observation", "L1", "L1", "Selection", **portfolio.selection(winner, rewards, codes))
        if not passes(tests[winner], [spec]) and mode == "guide":
            revised = portfolio.revision(msg, spec, codes[winner], tests[winner])
            db.send("control", "L1", "L1", "Repair", basis=version(codes[winner]), strategy="guide")
            meter.totals["repairs"] += 1
            inspect(2, generate(2, temperatures[2], revised))
            if scores[-1] > scores[winner]:
                winner = 2
        db.send("observation", "L1", "L1", "FinalChoice", **portfolio.selection(winner, scores, codes))
        if passes(tests[winner], [spec]):
            value = workflow.join([codes[winner]])
            require(passes(meter.test("qa", value, [spec], final=True), [spec]), "inspection failed")
            guard.check()
            # Grading vocabulary only. No Release, GOV permit or public dispatch.
            save_new(db.path/"delivery.zip", package({"solution.py": value}))
            status, reason = "Delivered", ""
    except Halt as exc:
        status, reason = exc.status, str(exc)
    if codes:
        save_new(db.path/"first.py", workflow.join([codes[0]]).encode())
    stats = dict(task=src.stem, attachment=guard.pins.hashes["order"], seed=seed,
                 status=status, reason=reason, rewards=scores, mode=mode,
                 measurement_only=True, profile=version(model.profile), **meter.totals)
    ref = db.put("L3", "summary", stats)
    db.put("L4", "decision", dict(summary=ref, next="MeasureOnly"))
    db.seal()
    audit(db.path)
    return stats


def run(out):
    out.mkdir()
    store = Plant(out)
    data = {}
    with Local() as model:
        tasks = [Path("examples/e8/moss.json"), Path("examples/e7/external/violet.json")]
        for src, modes in zip(tasks, (("sample", "guide"), ("guide", "sample"))):
            for mode in modes:
                name = mode+"-"+src.stem
                start = time.monotonic_ns()
                row = bench(store, model, src, name, mode)
                data[name] = dict(row, elapsed_ns=time.monotonic_ns()-start)
                print(name, row["status"], row["rewards"], flush=True)
    def rank(mode):
        rows = [row for row in data.values() if row["mode"] == mode]
        return (sum(r["status"] == "Delivered" for r in rows),
                sum(max(r["rewards"], default=0) for r in rows), -sum(r["elapsed_ns"] for r in rows))
    save_new(out/"search.json", encode(dict(rows=data, chosen=max(("sample", "guide"), key=rank))))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
