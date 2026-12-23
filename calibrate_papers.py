"""Select a method family on held-out orders before presenting a candidate for qualification."""
import argparse
from pathlib import Path
from time import monotonic_ns

from cpe.evidence.planning import SCOPE, FEATURES
from cpe.methods import compete, eligible, select, strata
from cpe.plant import digest, read, require, decode, encode, save_new
from learn_papers import pairs


def fit(held, create):
    directory = Path("records/e30/learning")
    history = (27, 28, 29)
    sources = [digest(read(Path(f"records/e{k}/results.json"))) for k in history]
    if held:
        start = monotonic_ns()
        rows = [r for k, file in zip(history, held, strict=True) for r in pairs(k, file)]
        before = monotonic_ns()
        scores = compete(SCOPE, FEATURES, rows, sources)
        support = strata(rows, FEATURES)
    else:
        require(not create, "regrading required")
        scores = decode(read(directory/"validation.json"))
        support = decode(read(directory/"support.json"))
    chosen = select(scores)
    policy = eligible(SCOPE, FEATURES, support, sources, chosen)
    if create:
        end = monotonic_ns()
        directory.mkdir(parents=True)
        save_new(directory/"cost.json", encode(dict(extra_inferences=0, pairs=len(rows),
                                                    audit_ns=before-start, fit_ns=end-before)))
    for name, data in (("validation", scores), ("support", support), ("policy", policy)):
        path = directory/(name+".json")
        if create:
            save_new(path, encode(data))
        require(read(path) == encode(data), "selection drift")
    print("selected minima", chosen, "rules", len(policy["rules"]), "pin", digest(encode(policy)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--held", nargs=3, type=Path)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    fit(args.held, args.write)
