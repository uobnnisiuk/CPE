"""Offline adverse cases against the released research records. No live equipment or writes there."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory

from bench_playbook import cohort, extract
from cpe.plant import Halt, Plant, audit, decode, digest, encode, read, require
from cpe.studio.runtime import verify
from studio_evidence import check


def reject(fn, reason):
    try:
        with redirect_stdout(StringIO()):
            fn()
    except Halt as exc:
        require(str(exc) == reason, f"unexpected refusal {exc}")
        return reason
    raise AssertionError("accepted altered material")


def exercise(source, records):
    outcomes = {}
    modes = decode(read(source/"manifest.json"))["modes"]
    _, orders = cohort(source, modes)
    mode, key = modes[0], next(iter(orders))
    with TemporaryDirectory() as tmp:
        root = Path(tmp)/mode
        extract(read(records/(mode+".zip")), root, orders)
        plant = Plant(root/key)
        raw = orders[key]

        def confirm():
            return verify(plant.root, raw, mode)

        status = confirm()
        plant.request_stop()
        outcomes["stopped"] = reject(confirm, "GOV stop")
        plant.resume()
        require(confirm() == status, "resume changed decision")
        outcomes["wrong_request"] = reject(lambda: verify(plant.root, raw+b" ", mode), "order mismatch")
        job = plant.lookup("job")
        seal = audit(job)
        # Even a fresh manifest should not make a changed G2 reproducible.
        (job/"g2.json").write_bytes(encode(dict(operations=[])))
        seal["g2.json"] = digest(read(job/"g2.json"))
        (job/"manifest.json").write_bytes(encode(seal))
        audit(job)
        outcomes["resealed_graph"] = reject(confirm, "studio ledger drift")

    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        cases = copytree(source, base/"examples")
        result = copytree(records, base/"records")

        def review():
            return check(cases, result)

        criteria = cases/"criteria.json"
        pins = read(criteria)
        criteria.write_bytes(encode({}))
        outcomes["missing_criteria"] = reject(review, "exam coverage")
        criteria.write_bytes(pins)
        rows = result/"results.json"
        raw = read(rows)
        report = decode(raw)
        row = next(r for arm in report["arms"].values() for r in arm.values() if "current" in r["grades"])
        row["file"] = None if row["file"] else "article.txt"
        rows.write_bytes(encode(report))
        outcomes["false_dispatch_claim"] = reject(review, "dispatch")
        rows.write_bytes(raw)
        attached = result/"products"/"extra.txt"
        attached.parent.mkdir(exist_ok=True)
        attached.write_bytes(b"unapproved")
        outcomes["unapproved_file"] = reject(review, "outside release")
        attached.unlink()
        deliveries = sorted((result/"products").glob("*/*/runs/dispatch"))
        if deliveries:
            job = deliveries[0]
            seal = audit(job)
            ticket = decode(read(job/"permit.json"))
            ticket["product"] = "0"*64
            (job/"permit.json").write_bytes(encode(ticket))
            seal["permit.json"] = digest(read(job/"permit.json"))
            (job/"manifest.json").write_bytes(encode(seal))
            outcomes["resealed_permit"] = reject(review, "permit")
    return outcomes


if __name__ == "__main__":
    print(json.dumps(exercise(Path("examples/e48"), Path("records/e48")), indent=2, sort_keys=True))
