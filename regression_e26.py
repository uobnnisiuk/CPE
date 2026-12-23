"""Replay E24-E26 responses on patched lines. No new inference or model scoring."""
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_e6 import freeze
from audit_e9 import Replay
from audit_e24 import ROOT, CONTROLLERS, PROFILE
from bench_e24 import harness, install
from cpe.plant import audit, decode, digest, read, require
from recheck_e7 import unpack

PATCH = "94b90a287ebc2f213e76f4f797145d510c1e2b5f"
FINAL = "8c8bace094ee2acbfcaa6112924d9353704e371e"


def replay(era, mode, controller):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        line = freeze(root, controller)
        origin = root/"original"
        unpack(ROOT/f"records/e{era}"/mode/"traces.zip", origin)
        settings = install(line, line.plant, era, mode)
        allowed = line.runtime.plugins.Selection(harness=harness(mode))
        runs = sorted((origin/"runs").iterdir())
        for source in runs:
            old = audit(source)
            name = source.name
            src = ROOT/f"examples/e{era}"/(name+".json")
            qa = origin/"qa"/src.name
            request = decode(read(src))["request"]
            events = [decode(row) for row in read(source/"events.jsonl").splitlines()]
            model = Replay(PROFILE, [e["details"] for e in events if e["event"] == "Inference"])
            row = line.runtime.submit(line.plant, name, request, src, model, selection=allowed,
                                      assurance=qa, expected_assurance=digest(read(qa)), route="single",
                                      **settings)
            path = line.plant.lookup(name)
            manifest = audit(path)
            require(next(model.calls, None) is None and old.keys() == manifest.keys(), "trace shape")
            prior = decode(read(source/"summary.json"))
            require(row == dict(prior, inference_ns=row["inference_ns"], test_ns=row["test_ns"]),
                    "behavior or budget drift")
            require(all(old.get(k) == manifest.get(k) for k in ("first.py", "delivery.zip")), "products")
            if row["status"] == "Delivered":
                line.verify(path, src, request, qa, line.plant.root/"stock.json" if settings else None)
        return len(runs)


if __name__ == "__main__":
    for ref, eras in ((PATCH, [25]), (FINAL, [24, 25, 26])):
        n = sum(replay(e, m, ref) for e in eras for m in CONTROLLERS[e])
        print(ref, n, "orders. PASS decisions, first products, deliveries and consumption except timing")
