"""Offline IMP. Inspect only post-seal pairs and publish aggregate support for a method."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns

import grade_papers
from audit_papers import study, restore
from bench_papers import ORDERS, PINS
from cpe.evidence.planning import SCOPE, FEATURES
from cpe.methods import combine, delegate, observe, propose, strata
from cpe.evidence.documents import signals
from cpe.plant import digest, decode, encode, read, require, save_new


def pairs(era, held):
    study(era, held)
    sets = []
    with TemporaryDirectory() as folder:
        for mode in ("index", "reader"):
            tmp = Path(folder)/mode
            restore(Path(f"records/e{era}/{mode}.zip"), tmp, ORDERS[era].split())
            grade_papers.main(era, tmp/"runs", held, PINS[era], tmp/"graded")
            sets.append(decode(read(tmp/"graded")))
        for name in ORDERS[era].split():
            run = Path(folder)/"index"/"runs"/name
            signals_list = decode(read(run/"g2.json"))["ranking"]
            # A missing candidate gives no positive evidence to the optimizer.
            tags = signals(decode(read(Path(f"examples/e{era}/{name}.json"))), signals_list)
            answers = [s[name]["supported"] or [False]*len(signals_list) for s in sets]
            for i, (row, a, b) in enumerate(zip(signals_list, *answers, strict=True)):
                yield ((era, name), i, row, a, b), tags[i]


def train(era, held, write=False):
    directory = Path(f"records/e{era}/learning")
    history = list(range(27, era))
    sources = [digest(read(Path(f"records/e{k}/results.json"))) for k in history]
    if held:
        start = monotonic_ns()
        rows = [row for k, f in zip(history, held, strict=True) for row in pairs(k, f)]
        tested = monotonic_ns()
        evidence = (observe((row for row, _ in rows), FEATURES) if era == 28
                    else strata(rows, FEATURES))
    else:
        require(not write, "qualification required")
        evidence = decode(read(directory/"support.json"))
    policy = (propose if era == 28 else combine)(SCOPE, FEATURES, evidence, sources)
    if held and era == 29:
        old = decode(read(Path("records/e28/learning/policy.json")))
        comparison = dict(previous=0, revised=0, withdrawn=0, mistakes_removed=0, added=0)
        from cpe.methods import assign
        for (_, _, signals_row, correct, _), tags in rows:
            prior = assign(old, SCOPE, FEATURES, [signals_row], True, False)[0]
            now = delegate(policy, SCOPE, FEATURES, [signals_row], [tags], True, False)[0]
            require(not now or correct, "conflicting training evidence")
            comparison["previous"] += prior
            comparison["revised"] += now
            comparison["withdrawn"] += prior and not now
            comparison["mistakes_removed"] += prior and not correct and not now
            comparison["added"] += now and not prior
        if write:
            directory.mkdir(parents=True, exist_ok=True)
            save_new(directory/"change.json", encode(comparison))
        require(read(directory/"change.json") == encode(comparison), "comparison drift")
    if write:
        stop = monotonic_ns()
        directory.mkdir(parents=True, exist_ok=True)
        save_new(directory/"cost.json", encode(dict(audit_ns=tested-start, fit_ns=stop-tested,
                                                     pairs=len(rows), extra_inferences=0)))
        save_new(directory/"support.json", encode(evidence))
        save_new(directory/"policy.json", encode(policy))
    require(read(directory/"support.json") == encode(evidence)
            and read(directory/"policy.json") == encode(policy), "learning drift")
    print(policy.get("support", policy.get("rules")), digest(encode(policy)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("era", type=int, choices=(28, 29))
    p.add_argument("--held", nargs="+", type=Path)
    p.add_argument("--write", action="store_true")
    train(**vars(p.parse_args()))
