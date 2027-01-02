"""Known cases only. Investigator-selected scopes, public observations, no production edits."""
from pathlib import Path
import sys

from cpe.generative.worker import exact
from cpe.plant import decode, encode, read, require, version
from cpe.studio import crosscheck
from study_outcome import receipts


def compare(era, mode, step, name):
    root = Path("records") / era
    order, book, _ = receipts(root, mode, "q2")
    draft = book["attempts"][step-1]
    text = draft["text"]
    require(order == decode(read(Path("examples") / era / "q2.json"))
            and draft["calls"] == 4 and draft["plan"]["route"] == "assemble"
            and draft["screen"].get("layout"), "different starting point")
    api, = [a for a in order["api"] if a["name"] == name]
    cases = [(tuple(t["args"][0]), t["expected"]) for t in api["tests"]]
    require(all(len(xs) == len(ys) > 0 for xs, ys in cases), "not a per-entry report")
    # Two different required outputs for the same item refute stateless per-item output.
    expected = {}
    for xs, ys in cases:
        for x, y in zip(xs, ys, strict=True):
            expected.setdefault(x, set()).add(y)
    conflicts = [dict(item=x, values=sorted(v)) for x, v in expected.items() if len(v)>1]

    # Observe the unchanged, complete version twice through the bounded linked worker.
    queries = list(dict.fromkeys(q for xs, _ in cases for i, x in enumerate(xs, 1)
                                 for q in ((x,), xs[:i])))
    observed, executions = {}, 0
    for start in range(0, len(queries), 8):
        tests = [dict(args=[list(q)]) for q in queries[start:start+8]]
        view = dict(order, api=[dict(a, tests=tests) for a in order["api"]])
        batch = crosscheck.sample(view, text)
        executions += batch["executions"]
        for row in batch["rows"].values():
            observed[tuple(row["xs"])] = row["outputs"][name]
    require(observed.keys() == set(queries) and all(
        type(v) is list and len(q) == len(v) for q, v in observed.items()), "incomplete probe")

    rows = []
    for xs, ys in cases:
        rows.append(dict(xs=list(xs), expected=ys, whole=observed[xs],
                         singleton=[observed[(x,)][0] for x in xs],
                         prefix=[observed[xs[:i]][-1] for i in range(1, len(xs)+1)]))
    passed = [c["result"] == "passed" for c in draft["trace"]["conditions"] if c["name"] == name]
    require([exact(r["whole"], r["expected"]) for r in rows] == passed, "public result drift")
    scores = {k:dict(reports=sum(exact(r[k], r["expected"]) for r in rows),
                     entries=sum(exact(x, y) for r in rows
                                 for x, y in zip(r[k], r["expected"], strict=True)))
              for k in ("whole", "singleton", "prefix")}
    if era == "e265":
        prior = decode(read(root / "scope.json"))
        split = prior["split"]
        require(text == prior["products"]["base"] and split["screen"]["verdict"] == "Pass"
                and split["tests"] == [dict(args=[[x]], expected=[y])
                    for x, y in zip(*cases[-1], strict=True)]
                and exact(rows[-1]["singleton"], cases[-1][1]), "E265 comparison drift")
    return dict(order=version(order), product=version(text), mode=mode, step=step,
                target=name, conflicts=conflicts, queries=len(queries),
                worker_runs=executions, scores=scores, rows=rows)


def study():
    return dict(e265=compare("e265", "baseobservea", 2, "small_boxes"),
                e261=compare("e261", "baseretunea", 1, "headings"))


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(study()))
