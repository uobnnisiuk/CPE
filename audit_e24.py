"""Replay every acquisition run, including qualification, before admitting evidence to IMP."""
import argparse
from contextlib import contextmanager
from functools import partial
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from audit_e6 import freeze
from audit_e9 import rescore
from audit_e20 import PROFILE, measure, summarize
from bench_e24 import ORDERS, harness, install
from cpe.plant import decode, digest, encode, read, require, save_new, version
from recheck_e7 import unpack


ROOT = Path(__file__).resolve().parent
# Never select controller code, grader, model or QA policy from a trace.
BASE = "e31f53a679b53950d36929e9666a4779f0779f6d"
SECOND = "b5bcc9400c4c6b08aaf49317e33dd055e892a722"
THIRD = "3e93724f2ed8703b59be7f43227612777038ca9b"
CONTROLLERS = {24: dict(menu=BASE, replan=BASE), 25: dict(menu=SECOND, reuse=SECOND),
               26: dict(menu=THIRD, first=THIRD, second=THIRD, compose=THIRD)}
GRADERS = {24: "1755161992b21414a0b7572bf3a1ef2e83848ae8d10870e47663411dff3e11d2",
           25: "168087484c80deb6e2902ca7fb3cfee77287a9e7f17b841f31e9748fa58565d7",
           26: "568292db9c11055d652cfd3181c769007a00e2c3c15bf9deb26d90904e7b531d"}


def qualification(src, qa, grader):
    """Rebuild the separate installation approval from the committed public inputs."""
    raw = read(src)
    extra = read(src.parent/"checks"/src.name)
    require(digest(raw) == grader.PUBLIC_HASHES[src.stem]
            and digest(extra) == grader.CHECK_HASHES[src.stem], "contract or check substitution")
    policy = decode(extra)
    approval = encode(dict(contract="examples/1", attachment=digest(raw), policy=policy))
    require(len(decode(raw)["interface"]["tests"]) == 5 and len(policy) == 12
            and read(qa) == approval, "changed qualification")
    return digest(approval)


def observe(line, mode, path, qa, grader, worker, pins, elapsed, grade, options):
    """Use E20's complete replay with the same additional gate for submit and verify."""
    require(path.name == qa.stem, "order binding")
    src = grader.PUBLIC/qa.name
    approval = qualification(src, qa, grader)
    runtime = SimpleNamespace(plugins=line.runtime.plugins,
                              submit=partial(line.runtime.submit, assurance=qa,
                                             expected_assurance=approval, **options))
    trace = dict(stock=line.plant.root/"stock.json") if options else {}
    bound = SimpleNamespace(plant=line.plant, runtime=runtime,
                            verify=partial(line.verify, assurance=qa, **trace))
    require(all(type(grade[k]) is bool for k in
                ("accepted", "delivered", "first", "false_accept", "inconclusive")), "grade type")
    row = measure(bound, harness(mode), path, grader, worker, pins, elapsed, grade)
    graph = decode(read(path/"g2.json")) if row["revisions"] else None
    terms = graph["revisions"][-1]["terms"] if graph else {}
    proof = decode(read(path/"evidence.json")) if (path/"evidence.json").exists() else None
    if row["delivered"]:
        checks = decode(read(path/"g1.json"))["ac"][-1]
        require(graph and proof
                and checks == dict(contract="examples/1", approval=approval,
                                   checks=proof["checks"], count=17)
                and proof["result"]["checked"] == 17
                and graph["active"] == row["revisions"][-1]["ref"]
                and terms.keys() == decode(read(src))["interface"]["fields"].keys(),
                "incomplete qualification or graph")
    if options:
        events = list(map(decode, read(path/"events.jsonl").splitlines()))
        match, = [e["details"] for e in events if e["event"] == "Matched"]
        require(match["stock"] == options["expected_stock"], "edition mismatch")
        selected = match["selected"]
        row.update(bindings=selected, bound=len(selected), deterministic=row["accepted"] and not row["calls"],
                   derived=sum(v["op"] != "direct" for v in selected.values()),
                   mixed=row["accepted"] and bool(row["calls"] and selected))
    return dict(row, approval=approval, terms=terms, public=grade["public"],
                private=grade["private"], qa_checked=proof["result"]["checked"] if proof else 0)


def cohort(root, dest, era, mode, grader, worker, held):
    ref = CONTROLLERS[era][mode]
    archive = dest/mode/"traces.zip"
    require(archive.is_file() and not archive.is_symlink(), "trace inventory")
    unpack(archive, root)
    require({p.name for p in root.iterdir()} == {"runs", "grade.json", "times.json", "qa"},
            "unexpected archive contents")
    tasks = ORDERS[era].split()
    grades, times = (decode(read(root/name)) for name in ("grade.json", "times.json"))
    require(times["ref"] == ref and times["mode"] == mode
            and type(times["startup_ns"]) is int and times["startup_ns"] > 0
            and {p.name for p in (root/"runs").iterdir()} == set(tasks) == grades.keys()
            == times["orders"].keys() == grader.PUBLIC_HASHES.keys() == grader.CHECK_HASHES.keys()
            and {p.name for p in (root/"qa").iterdir()} == {k+".json" for k in tasks},
            "cohort or controller binding")
    line = freeze(root, ref)
    options = install(line, line.plant, era, mode)
    require(times.get("stock") == options.get("expected_stock") and
            (not options or type(times["install_ns"]) is int and times["install_ns"] > 0), "installation")
    station = import_module(line.runtime.__package__+".llama").Local("q40")
    require(version(station.profile) == version(PROFILE), "model or settings")
    pins, rows = {}, {}
    for task in tasks:
        rows[task] = observe(line, mode, root/"runs"/task, root/"qa"/(task+".json"), grader,
                             worker, pins, times["orders"][task], grades[task], options)
    require(version(pins) == grader.PINS, "blind grade commitment")
    if held is not None:
        rescore(root, grader, held)
    total = summarize(rows, times["startup_ns"])
    if options:
        total.update(install_ns=times["install_ns"], stock=times["stock"])
    print(f'{mode}: {total["accepted"]}/{total["n"]} accepted, {total["escapes"]} escapes, '
          f'{total["elapsed_s"]:.3f}s, {total["calls"]} calls, {total["tokens"]} tokens, '
          f'{total["good_per_hour"]:.2f}/h')
    return dict(controller=ref, grading=digest(read(root/"grade.json")), total=total, runs=rows)


@contextmanager
def verified_runs(era=24, held=None, *, write=False):
    """Yield (report, unpacked roots keyed by mode) only after the entire cohort passes."""
    source = ROOT/f"grade_e{era}.py"
    require(digest(read(source)) == GRADERS[era], "grader version")
    grader = import_module(source.stem)
    require(Path(grader.__file__).resolve() == source, "grader location")
    dest = ROOT/f"records/e{era}"
    with TemporaryDirectory() as tmp:
        worker = Path(tmp)/"worker.py"
        save_new(worker, grader.inspector()[1])
        roots = {mode: Path(tmp)/mode for mode in CONTROLLERS[era]}
        groups = {mode: cohort(root, dest, era, mode, grader, worker, held)
                  for mode, root in roots.items()}
        products = {f"{mode}-{task}.zip": row["delivery"] for mode, group in groups.items()
                    for task, row in group["runs"].items() if row["delivered"]}
        require({p.name: digest(read(p)) for p in (dest/"products").iterdir()} == products,
                "product inventory")
        report = dict(groups=groups, model=PROFILE, grading=grader.PINS, grader=GRADERS[era])
        target = dest/"results.json"
        if write:
            save_new(target, encode(report))
        require(read(target) == encode(report), "changed metrics")
        yield report, roots


def check(era=24, held=None, write=False):
    with verified_runs(era, held, write=write) as (report, _):
        print(f"PASS E{era} public replay, qualification, costs and products",
              "with independent regrading" if held is not None else "(recorded private verdicts)")
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("era", type=int, choices=CONTROLLERS)
    parser.add_argument("--held", type=Path)
    parser.add_argument("--write", action="store_true")
    check(**vars(parser.parse_args()))
