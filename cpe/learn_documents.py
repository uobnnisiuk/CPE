"""Offline IMP job for a fresh, operator-approved collection of document trials.

Two sealed trials per order, same controller and same private QA. This
process may propose a method. It cannot register, enable or dispatch one.
"""
import argparse
from pathlib import Path
from time import monotonic_ns

from .assess import verify
from .evidence.documents import signals
from .evidence.equipment import review
from .evidence.planning import FEATURES, SCOPE
from .generative.llama import Local
from .methods import compete, eligible, select, strata
from .orders.runtime import unpack_product
from .plant import audit, decode, digest, encode, read, require, save_new, version


def inspect(path, seal, mode, attachment, approval, order):
    def unchanged():
        require(not path.is_symlink() and digest(read(path/"manifest.json")) == seal, "unapproved ledger")
        return audit(path)

    files = unchanged()
    result = verify(path, attachment, Local("q40").profile, mode=mode, **approval)
    require(result["mode"] == mode and result["reason"] in ("", "QA denied")
            and result["tools"] == 2, "incomplete experience")
    proof = decode(read(path/"evidence.json"))
    products = unpack_product(read(path/"candidate.zip"), decode(read(path/"g3.json"))["artifacts"])
    verdict = review((approval["review_file"], approval["review_pin"], approval["review_key"]),
                     dict(products=products, files=order))
    require(proof["result"]["verdict"] == "Pass" and
            proof["properties"] == {k: v for k, v in verdict.items() if k != "supported"} and
            (result["status"] == "Delivered") == all(verdict["supported"]), "unverified review")
    ranking = decode(read(path/"g2.json"))["ranking"]
    require(unchanged() == files, "experience changed")
    return ranking, verdict["supported"]


def collect(cases, root):
    require(type(cases) is list and 5 <= len(cases) <= 100, "paired collection size")
    seen = set()
    for case in cases:
        require(type(case) is dict and case.keys() == {"attachment", "review", "pin", "key", "index", "reader"}
                and all(type(case[k]) is str for k in ("attachment", "review", "pin", "key")), "experience contract")
        src = root/case["attachment"]
        raw = read(src)
        order = decode(raw)
        # A retitle, change in event ID, formatting or source permutation is not new support.
        identity = version(sorted(s["text"] for s in order["sources"]))
        require(identity not in seen, "repeated evidence")
        seen.add(identity)
        pin, key = case["pin"], case["key"]
        approval = dict(review_file=root/case["review"], review_pin=pin, review_key=key,
                        expected_order=digest(raw), expected_review=version(dict(pin=pin, key=key, order=digest(raw))))
        answers = []
        for mode in ("index", "reader"):
            run = case[mode]
            require(type(run) is dict and run.keys() == {"path", "seal"}, "unbound run")
            ranking, supported = inspect(root/run["path"], run["seal"], mode, src, approval, order)
            answers.append(supported)
        require(read(src) == raw and digest(read(approval["review_file"])) == pin, "changed inputs")
        tags = signals(order, ranking)
        for slot, (features, tag, cheap, baseline) in enumerate(zip(ranking, tags, *answers, strict=True)):
            yield (identity, slot, features, cheap, baseline), tag


def optimize(rows, sources):
    validation = compete(SCOPE, FEATURES, rows, sources)
    evidence = strata(rows, FEATURES)
    policy = eligible(SCOPE, FEATURES, evidence, sources, select(validation))
    return dict(validation=validation, support=evidence, policy=policy)


def propose(batch, approval, output):
    start = monotonic_ns()
    raw = read(batch)
    require(digest(raw) == approval, "unapproved batch")
    rows = list(collect(decode(raw), batch.parent))
    admitted = monotonic_ns()
    proposed = optimize(rows, [approval])
    end = monotonic_ns()
    require(read(batch) == raw, "batch changed")
    output.mkdir(mode=0o700)
    for name, value in proposed.items():
        save_new(output/(name+".json"), encode(value))
    report = dict(state="Proposal", source=approval, pairs=len(rows), audit_ns=admitted-start,
                  fit_ns=end-admitted, extra_inferences=0, files={k: version(v) for k, v in proposed.items()})
    save_new(output/"proposal.json", encode(report))
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("batch", type=Path)
    cli.add_argument("approval")
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    print(encode(propose(**vars(args))).decode())
