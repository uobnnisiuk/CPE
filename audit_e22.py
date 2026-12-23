"""Replay single-question experiments, including method selection and cumulative costs."""
import argparse
from fractions import Fraction
from importlib import import_module
from itertools import combinations
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_e6 import freeze
from audit_e8 import files
from audit_e9 import rescore
from audit_e20 import PROFILE, measure, summarize
from cpe.plant import audit, decode, digest, encode, read, require, save_new, version
import grade_e22
from recheck_e7 import unpack

REF = "3e2dccf0b55f3d3eef60276ef8bc292811c7041f"
DEST = Path(__file__).resolve().parent/"records/e22"
COSTS = ("transitions", "reductions", "combinations")


def disagreement(clarify, api, choices, args):
    """Count disagreeing pairs directly, separately from the planner's histogram."""
    score = Fraction(0)
    for terms in choices.values():
        if len(terms) >= 2:
            outputs = [clarify.vector(t, api, args) for t in terms]
            score += Fraction(sum(a != b for a, b in combinations(outputs, 2)),
                              len(terms)*(len(terms)-1)//2)
    return score


def inquiry(line, root, task, mode, grader):
    clarify = import_module(line.runtime.__package__+".clarify")
    hypotheses = import_module(line.runtime.__package__+".hypotheses")
    src = grader.INITIAL/(task+".json")
    pool_src = grader.INITIAL/(task+"-pool.json")
    original, candidates = read(src), read(pool_src)
    require(digest(original) == grader.INITIAL_HASHES[task] and
            digest(candidates) == grader.POOL_HASHES[task], "initial order or pool")
    order, pool = decode(original), decode(candidates)
    args = (line.plant, task, src, pool_src, mode)
    issued = clarify.prepare(*args)
    raw = read(root/"queries"/(task+".json"))
    query = decode(raw)
    require(digest(raw) == issued["target"], "question replay")
    index = query["index"]
    require(type(index) is int and 0 <= index < len(pool) == len(query["scores"]) == 32,
            "input candidates")
    scores = [disagreement(clarify, order["interface"], query["candidates"], args) for args in pool]
    require(query["scores"] == list(map(float, scores)), "disagreement scores")
    if mode == "diverse":
        for terms in query["candidates"].values():
            behaviors = {tuple(clarify.vector(term, order["interface"], x) for x in pool)
                         for term in terms}
            require(len(behaviors) == len(terms), "duplicate behavioral votes")
    best = scores.index(max(scores))
    require(index == (0 if mode == "passive" else best), "question selection")
    final = decode(read(root/"orders"/(task+".json")))
    answer = final["interface"]["tests"][-1]
    require(version(answer["args"]) == version(pool[index]), "answer to different question")
    # owner_e22 serializes the selected public answer in original field order.
    expected = {k: answer["expected"][k] for k in order["interface"]["fields"]}
    response = dict(question=issued["target"], answer=dict(args=pool[index], expected=expected))
    reply = line.plant.root/(task+".json")
    save_new(reply, json.dumps(response).encode())
    bound = clarify.prepare(*args, reply=reply)
    require(bound["target"] == grader.PUBLIC_HASHES[task], "contract revision")
    for step in (".intake-ask", ".intake-bind"):
        path = root/step/task
        audit(path)
        require(files(path) == files(line.plant.root/step/task), "intake replay")

    events = list(map(decode, read(root/"runs"/task/"events.jsonl").splitlines()))
    actual, = [e["details"]["record"]["slots"]["harness"]["id"]
               for e in events if e["event"] == "PluginSet"]
    api = final["interface"]
    feasible = hypotheses.search(api, list(api["fields"]), {})
    require(actual == bound["route"] == ("menu" if all(feasible["options"].values()) else "clean"),
            "production method")
    return query, actual, bound["eliminated"], feasible


def cohort(root, dest, mode, ref, grader, worker, held):
    tasks = tuple(grader.INITIAL_HASHES)
    unpack(dest/mode/"traces.zip", root)
    require({p.name for p in root.iterdir()} ==
            {"grade.json", "times.json", "queries", "orders", "runs", ".intake-ask", ".intake-bind"},
            "archive")
    times, grades = (decode(read(root/k)) for k in ("times.json", "grade.json"))
    require(times["ref"] == ref and times["mode"] == mode
            and type(times["startup_ns"]) is int and times["startup_ns"] > 0
            and times["orders"].keys() == times["preparation"].keys() == set(tasks)
            == grades.keys(), "cohort")
    for folder in ("runs", ".intake-ask", ".intake-bind"):
        require({p.name for p in (root/folder).iterdir()} == set(tasks), "run inventory")
    for folder in ("queries", "orders"):
        require({p.name for p in (root/folder).iterdir()} == {k+".json" for k in tasks},
                "clarification inventory")
    grader.configure(root/"orders")
    line = freeze(root, ref)
    rows, pins = {}, {}
    for task in tasks:
        query, route, eliminated, feasible = inquiry(line, root, task, mode, grader)
        production = times["orders"][task]
        prep = times["preparation"][task]
        require(type(prep) is int and 0 < prep < 100*10**9, "preparation time")
        row = measure(line, route, root/"runs"/task, grader, worker, pins, production,
                      grades[task], spent_ns=prep)
        if route == "clean":
            row.update(searches=0, rejected_designs=0, invalidated=0)
        require(row["searches"] == int(route == "menu"), "production search count")
        # Issue once, issue again to validate the question, then check feasibility.
        for key in (*COSTS, "searches"):
            row["production_"+key] = row.get(key, 0)
            row["preparation_"+key] = 3 if key == "searches" else 2*query["cost"][key]+feasible[key]
            row[key] = row["preparation_"+key] + row["production_"+key]
        elapsed = prep + production
        require(elapsed <= 100*10**9 or not row["delivered"], "late delivery")
        candidates = list(map(len, query["candidates"].values()))
        # Two question passes examine each input in ambiguous fields. Finalization
        # also evaluates every candidate on the answer, even a singleton.
        vectors = 2*len(query["scores"])*sum(n for n in candidates if n >= 2)+sum(candidates)
        row.update(harness=route, menu=route == "menu", eliminated=eliminated,
                   hypotheses=sum(candidates), projection_calls=vectors,
                   query=dict(index=query["index"], score=query["scores"][query["index"]],
                              ref=version(query)),
                   elapsed_ns=elapsed, production_ns=production, preparation_ns=prep,
                   over_budget=elapsed > 100*10**9, control_ns=row["control_ns"]+prep,
                   unsuccessful_ns=0 if row["accepted"] else elapsed)
        rows[task] = row
    require(version(pins) == grader.PINS, "blind grade commitment")
    if held:
        rescore(root, grader, held)
    total = summarize(rows, times["startup_ns"])
    print(f'{mode}: {total["accepted"]}/{total["n"]} accepted, {total["escapes"]} escapes, '
          f'{total["eliminated"]} excluded, {total["elapsed_s"]:.3f}s, '
          f'{total["tokens"]} tokens, {total["good_per_hour"]:.2f}/h')
    return dict(controller=ref, total=total, runs=rows)


def decision(groups):
    base, trial = (groups[k]["total"] for k in ("passive", "active"))
    conditional = (not (trial["escapes"] or trial["inconclusive"] or trial["over_budget"])
                   and trial["accepted"] >= max(2, base["accepted"])
                   and trial["eliminated"] > base["eliminated"]
                   and trial["good_per_hour"] >= 0.95*base["good_per_hour"])
    improved = conditional and (trial["good_per_hour"] > 1.05*base["good_per_hour"]
                                or trial["accepted"] > base["accepted"])
    return dict(conditional=conditional, improved=improved)


def audit_groups(dest, grader, controllers, held):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        worker = root/"worker.py"
        save_new(worker, grader.inspector()[1])
        groups = {mode: cohort(root/mode, dest, mode, ref, grader, worker, held)
                  for mode, ref in controllers.items()}
    products = {f"{mode}-{task}.zip": row["delivery"] for mode, group in groups.items()
                for task, row in group["runs"].items() if row["delivered"]}
    require({p.name: digest(read(p)) for p in (dest/"products").iterdir()} == products,
            "product inventory")
    return groups


def audit_experiment(dest, grader, controllers, choose, held, write, **extra):
    groups = audit_groups(dest, grader, controllers, held)
    report = encode(dict(groups=groups, decision=choose(groups), model=PROFILE, grading=grader.PINS,
                         **extra))
    target = dest/"results.json"
    if write:
        save_new(target, report)
    require(read(target) == report, "changed metrics")
    print(f"PASS {dest.name.upper()} questions, routing, costs, production and products",
          "including independent regrading and owner replies" if held else "(recorded private verdicts)")


def arguments(description, *, prior=False):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--held", type=Path)
    if prior:
        parser.add_argument("--prior-held", type=Path)
    parser.add_argument("--write", action="store_true")
    return vars(parser.parse_args())


def check(held, write):
    audit_experiment(DEST, grade_e22, dict(passive=REF, active=REF), decision, held, write)


if __name__ == "__main__":
    check(**arguments(__doc__))
