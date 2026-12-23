"""Offline IMP. Validate frozen public archives. Observe order outcomes, not answer keys."""
import argparse
from io import BytesIO
from pathlib import Path
from time import monotonic_ns
from zipfile import ZipFile

import audit_folio
import audit_papers
from cpe.folio import signals
from cpe.plant import decode, digest, encode, read, require, save_new, version
from cpe.reconsider import learn

# Only historical production can inform the E36 proposal. One issue per source family.
SETS = {27: "reader", 28: "reader", 29: "reader", 30: "reader",
        32: "contrast", 33: "fresh", 35: "contrast"}


def history():
    seen = set()
    for era, arm in SETS.items():
        path = Path(f"records/e{era}")
        orders = decode(read(path/"results.json"))[arm]["orders"]
        with ZipFile(path/(arm+".zip")) as z:
            for name, row in sorted(orders.items()):
                if era == 33 and not name.endswith("-first"):
                    continue
                src = read(Path(f"examples/e{era}")/(name+".json"))
                order = decode(src)
                identity = version(sorted(s["text"] for s in order["sources"]))
                require(identity not in seen and row["status"] in ("Blocked", "Delivered")
                        and not row["escape"] and row["accepted"] == (row["status"] == "Delivered"),
                        "unsupported experience")
                seen.add(identity)
                if era <= 30:
                    require(row["order"] == digest(src), "wrong episode")
                    with ZipFile(BytesIO(z.read(f"runs/{name}/candidate.zip"))) as candidate:
                        refs = [v["id"] for v in decode(candidate.read("evidence.json"))]
                else:
                    require(z.read(name+"/input.json") == src, "order mismatch")
                    offers = decode(z.read(name+"/runs/prepare/g3.json"))["offers"]
                    require(all(len(r) == 1 for r in offers), "ambiguous history")
                    refs = [r[0] for r in offers]
                picks = {f"q{i}": ref for i, ref in enumerate(refs, 1)}
                require(len(picks) == len(order["sections"]), "partial exposure")
                tags = {tag for _, tags in signals.observe(order, picks) for tag in tags}
                yield identity, not row["accepted"], sorted(tags)


def derive():
    cases = list(history())
    result = learn(cases, signals.SCOPE)
    result["support"] = {tag: dict(failed=sum(f for _, f, ts in cases if tag in ts),
                                   accepted=sum(not f for _, f, ts in cases if tag in ts))
                         for tag in sorted({t for _, _, ts in cases for t in ts})}
    result["archives"] = [digest(read(Path(f"records/e{era}/{arm}.zip"))) for era, arm in SETS.items()]
    return result


def main(output, verify):
    start = monotonic_ns()
    for era in SETS:
        if era <= 30:
            audit_papers.study(era)
        else:
            audit_folio.audit_study(era)
    checked = monotonic_ns()
    result = derive()
    done = monotonic_ns()
    target = output/"proposal.json"
    if verify:
        from cpe.folio.reread import GUARDS, PROPOSAL
        require(version(result) == PROPOSAL and result["guards"] == list(GUARDS), "installation mismatch")
        require(read(target) == encode(result), "different proposal")
    else:
        output.mkdir(mode=0o700, exist_ok=True)
        save_new(target, encode(result))
        save_new(output/"cost.json", encode(dict(audit_ns=checked-start, fit_ns=done-checked, calls=0)))
    print("IMP", result["orders"], result["failures"], result["guards"], version(result))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument("--verify", action="store_true")
    main(**vars(cli.parse_args()))
