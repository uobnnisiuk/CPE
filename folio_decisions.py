"""Offline IMP comparison. No installation, approval, or production privileges."""
import argparse
from pathlib import Path
from zipfile import ZipFile

import audit_folio
import e37_evidence
from cpe.plant import decode, digest, encode, read, require, save_new, version


def judge(era, base, trial):
    """Use integer comparisons on the predeclared measures, not rounded percentages."""
    criteria = dict(no_escape=base["escape"] == trial["escape"] == 0,
                    coverage=base["questions"] == trial["questions"],
                    accuracy=base["primary_hits"] <= trial["primary_hits"],
                    sessions=base["review_sessions"] >= trial["review_sessions"],
                    workload=base["assessments"] >= trial["assessments"])
    if era == 35:
        criteria.update(completion=trial["accepted"] >= base["accepted"],
                        cost=trial["tokens"] <= base["tokens"],
                        time=trial["elapsed_ns"] <= base["elapsed_ns"],
                        benefit=trial["accepted"] > base["accepted"] or trial["tokens"]*100 <= base["tokens"]*95)
    else:
        require(era == 36, "uncommitted comparison")
        criteria.update(completion=trial["accepted"] > base["accepted"],
                        cost=trial["tokens"]*2 <= base["tokens"]*3,
                        throughput=trial["accepted"]*base["elapsed_ns"] >= base["accepted"]*trial["elapsed_ns"])
    return criteria


def paired(era, trial):
    audit_folio.audit_study(era)
    results = decode(read(Path(f"records/e{era}/results.json")))
    old, new = (results[a] for a in ("contrast", trial))
    require(old["orders"].keys() == new["orders"].keys(), "unpaired workloads")
    checks = judge(era, old["totals"], new["totals"])
    changes = {k: int(new["orders"][k]["accepted"])-int(row["accepted"]) for k, row in old["orders"].items()}
    return dict(checks=checks, changes=changes, evidence=version(results),
                baseline=old["totals"], candidate=new["totals"])


def ledger():
    results = {"35": paired(35, "focus"), "36": paired(36, "adaptive")}
    base = Path("records/e36")
    interruption = decode(read(base/"interruption.json"))["arms"]
    for arm, data in interruption.items():
        with ZipFile(base/(arm+".zip")) as archive:
            for key, original in data["orders"].items():
                before = decode(archive.read(key+"/runs/prepare/g3.json"))
                require(original["offers"] == version(before["offers"]) and
                        original["product"] == digest(archive.read(key+"/runs/job/delivery.zip")),
                        "interruption mismatch")
    directory = Path("records/e37")
    (solo, old), (group, new) = [e37_evidence.verify(directory/m, m) for m in e37_evidence.MODES]
    checks = dict(completion=solo["accepted"] == group["accepted"] == 2, identical=old == new)
    for key in ("human_votes", "human_sessions", "human_source_chars"):
        checks[key] = group[key] < solo[key]
    for key in ("calls", "tokens", "tools"):
        checks[key] = group[key] <= solo[key]
    results["37"] = dict(checks=checks, baseline=solo, candidate=group, evidence=version([old, new]))
    for era, record in results.items():
        record["protocol"] = digest(read(Path(f"docs/e{era}-protocol.md")))
        record["eligible_on_metrics"] = all(record["checks"].values())
        print(era, "metrics eligible", record["eligible_on_metrics"],
              "unmet", sorted(k for k, v in record["checks"].items() if not v))
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    target = Path("records/e37/metrics.json")
    expected = encode(ledger())
    if args.save:
        save_new(target, expected)
    require(expected == read(target), "metric drift")
