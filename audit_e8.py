"""Offline transcript, independent grade and fit checks. Never evaluate code in process."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_e5 import accept, exposure
from audit_e6 import Transcript, freeze, untimed, public_grade
from audit_e7 import behavior
from recheck_e7 import unpack
from cpe.generative import plugins, runtime
from cpe.generative.equipment import LIMITS
from cpe.generative.llama import PROFILE
from cpe.generative.verify import verify
from cpe.plant import Plant, audit, decode, digest, read, require, version
from compare_e8 import ARMS, MODE, PUBLIC, TASKS, produce
from results_e8 import results
import bench_e8
import external_e8
import grade_e8
import release_e8

E7 = grade_e8.BASE
PILOT = "896c85b046cfd5cc3f29f3a00a101e5350813dd9"
FIXED = "9cfebf129d94d7cabf4f81cf78e7f432050b8a0a"
RECORDS = Path("records/e8")


def files(folder):
    return {p.name: read(p) for p in folder.iterdir()}


def usage(folder, duration):
    audit(folder)
    events = [decode(row) for row in read(folder/"events.jsonl").splitlines()]
    stats = decode(read(folder/"summary.json"))
    calls, tests = exposure(events, stats, {}, 71)
    require(0 < stats["inference_ns"]+stats["test_ns"] <= duration <= 100*10**9 and
            all(u["state"] == "ok" for u in calls) and not stats["intervention"], "usage")
    return stats, calls, tests


def generated(controller, store, name, source, calls, route="single", **kw):
    model = Transcript(PROFILE, calls)
    controller.submit(store, name, decode(read(source))["request"], source, model,
                      route=route, **kw)
    require(next(model.calls, None) is None, "unconsumed generation")
    return files(store.lookup(name))


def compare_trace(old, new):
    require(behavior(old, legacy=False) == behavior(new, legacy=False), "control drift")
    def decisions(data):
        return [e for e in map(decode, data["events.jsonl"].splitlines())
                if e["event"] in ("Selection", "FinalChoice")]
    require(decisions(old) == decisions(new), "selector drift")


def pilot_and_search(root):
    pilot = freeze(root, PILOT)
    for path, row in decode(read(root/"calibration/pilot.json")).items():
        src = Path("examples/"+path+".json")
        name = "pilot-"+src.stem
        folder = root/"calibration/runs"/name
        stats, calls, _ = usage(folder, row.pop("elapsed_ns"))
        require(stats == row, "calibration metrics")
        prior = generated(pilot.runtime, pilot.plant, name, src, calls)
        require(untimed(prior) == untimed(files(folder)), "calibration drift")
    print("PASS 3 calibration orders at original revision")
    search = decode(read(root/"search/search.json"))
    require(search == decode(read(RECORDS/"search.json")), "search mismatch")
    original = decode(read(root/"original/bench.json"))
    store = Plant(root/"lab")
    mounted = Plant(root/"fit")
    ranks = {}
    for task, src in (("moss", Path("examples/e8/moss.json")), ("violet", Path("examples/e7/external/violet.json"))):
        common = None
        for mode in ("original", "sample", "guide"):
            name = mode+"-"+task
            initial = mode == "original"
            folder = root/("original" if initial else "search")/"runs"/name
            row = original[task] if initial else search["rows"][name]
            stats, calls, _ = usage(folder, row["elapsed_ns"])
            require(stats == {k: v for k, v in row.items() if k != "elapsed_ns"}, "search cost")
            model = Transcript(PROFILE, calls)
            if initial:
                external_e8.bench(store, model, src, name)
            else:
                bench_e8.bench(store, model, src, name, mode)
                first = [(c["message"], c["response"]) for c in calls[:2]]
                if common is None:
                    common = first
                require(first == common, "changed ablation inputs")
                ranks.setdefault(mode, []).append(row)
                fresh = generated(runtime, mounted, name, src, calls,
                                  selection=plugins.Selection(optimizer=mode))
                def signals(data):
                    return [(e["event"], {k:v for k,v in e["details"].items() if k != "elapsed_ns"})
                            for e in map(decode, data["events.jsonl"].splitlines())
                            if e["event"] in {"Inference", "Tested", "Selection", "FinalChoice"}]
                require(signals(fresh) == signals(files(folder)), "search integration drift")
            require(next(model.calls, None) is None and
                    untimed(files(store.lookup(name))) == untimed(files(folder)), "bench drift")

    def priority(mode):
        rows = ranks[mode]
        return (sum(r["status"] == "Delivered" for r in rows),
                sum(max(r["rewards"]) for r in rows), -sum(r["elapsed_ns"] for r in rows))
    require(max(ranks, key=priority) == search["chosen"] == MODE, "wrong choice")
    print("PASS original BestOfN 2, search 4, matched pairs and installation replay", MODE)


def grade_check(folder, held):
    grade_e8.main(folder/"runs", held, folder/"again.json")

    def normalized(file):
        result = decode(read(file))
        for g in result.values():
            g.pop("elapsed_ns")
        return result
    require(normalized(folder/"grade.json") == normalized(folder/"again.json"), "independent rescore")


def evaluate(root, held):
    data = root/"final"
    config = decode(read(data/"settings.json"))
    require(config["source"] == FIXED and config["optimizer"] == MODE and config["limits"] == LIMITS
            and config["seed"] == 71 and config["profile"] == PROFILE, "experiment settings")
    require(version(results(data)) == version(decode(read(RECORDS/"results.json"))), "aggregate drift")
    frozen = freeze(root, FIXED)
    base = freeze(root, E7)
    require(digest(read(base.worker)) == grade_e8.WORKER, "acceptance version")
    store = Plant(root/"current")
    products, pins = set(), {}
    for arm in ARMS:
        folder = data/arm
        scores = decode(read(folder/"grade.json"))
        times = {r["run"]: r["elapsed_ns"] for r in map(decode, read(folder/"timing.jsonl").splitlines())}
        for task in TASKS:
            name = arm+"-"+task
            path = folder/"runs"/name
            old = files(path)
            source = PUBLIC/(task+".json")
            score = scores[name]
            accept(old, score, False)
            public_grade(base.worker, True, source, old, score, pins)
            stats, calls, _ = usage(path, times[name])
            require(all(score[k+"_checked"] == 10 for k in ("private", "first_private")
                        if score[k] == "Pass"), "private coverage")
            installed = Transcript(PROFILE, calls)
            produce(store, installed, arm, task)
            require(next(installed.calls, None) is None, "extra calls")
            fresh = files(store.lookup(name))
            if arm == "external":
                require(not ({"permit.json", "gate.json", "g3.json"} & old.keys()) and
                        stats["measurement_only"] and untimed(old) == untimed(fresh), "bench isolation")
            else:
                cls = frozen.runtime.plugins.Selection
                choice = cls(optimizer=MODE) if arm == "integrated" else cls()
                exact = generated(frozen.runtime, frozen.plant, name, source, calls, selection=choice)
                require(untimed(old) == untimed(exact), "original trace")
                compare_trace(old, fresh)
                if arm == "standard":
                    prior = generated(base.runtime, base.plant, name, source, calls)
                    compare_trace(old, prior)
                if score["delivered"]:
                    request = decode(read(source))["request"]
                    require(frozen.verify(path, source, request) == verify(store.lookup(name), source, request),
                            "release chain")
                    if score["accepted"] and arm == "integrated":
                        product = RECORDS/"products"/(name+".zip")
                        require(read(product) == old["delivery.zip"], "product copy")
                        products.add(product.name)
                else:
                    require({"delivery.zip", "permit.json", "gate.json"}.isdisjoint(old), "quarantine")
        if held:
            grade_check(folder, held)
        print("PASS", arm, "4 orders, usage, prompt, public grades and selection history")
    require(version(pins) == grade_e8.PINS and products == {p.name for p in (RECORDS/"products").glob("*")},
            "pinned set or products")


def check_release(root):
    release = root/"release"
    unpack(RECORDS/"release.zip", release)
    record = decode(read(release/"release.json"))
    require(record["source"] == "39062efc1052bc43b68cf4beab8f79a1046116b7", "release revision")
    store = Plant(root/"release-replay")
    for mode, src in release_e8.CASES.items():
        name = "release-"+mode
        folder = release/"runs"/name
        row = record["outcomes"][name]
        stats, calls, _ = usage(folder, row["elapsed_ns"])
        require(row["summary"] == stats, "release costs")
        fresh = generated(runtime, store, name, src, calls, selection=plugins.Selection(optimizer=mode))
        require(untimed(files(folder)) == untimed(fresh), "release replay")
        if mode == "sample":
            verify(folder, src, decode(read(src))["request"])
            require(fresh["delivery.zip"] == read(RECORDS/"products/integrated-acorn.zip"), "release copy")
        else:
            _, known, _ = usage(root/"search/runs/guide-moss", 100*10**9)
            for group in calls, known:
                for item in group:
                    item.pop("elapsed_ns")
            require(calls == known and stats["status"] == "Exhausted" and
                    {"gate.json", "permit.json", "delivery.zip"}.isdisjoint(fresh), "guide mismatch")
    print("PASS post-fix production, sample delivery and guide quarantine")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--held", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        unpack(RECORDS/"traces.zip", root)
        pilot_and_search(root)
        evaluate(root, args.held)
        check_release(root)
    print("PASS E8 independent rescore" if args.held else "PASS E8 public replay")


if __name__ == "__main__":
    main()
