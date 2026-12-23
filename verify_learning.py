"""Exercise the installation IMP entry point on requalified prior trials without deploying anything."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from bench_papers import ORDERS, PINS
from confirm_papers import confirm
from cpe.learn_documents import propose
from cpe.plant import digest, encode, decode, read, require


def qualify(held):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        cases = []
        for era, source in zip((27, 28, 29), held, strict=True):
            confirm(era, source, export=root)
            for name in ORDERS[era].split():
                attachment = Path(f"examples/e{era}/{name}.json").resolve()
                entry = dict(attachment=str(attachment), review=str(source.resolve()), pin=PINS[era], key=name)
                for mode in ("index", "reader"):
                    location = root/f"e{era}-{mode}"/"runs"/name
                    entry[mode] = dict(path=str(location.relative_to(root)),
                                       seal=digest(read(location/"manifest.json")))
                cases.append(entry)
        batch = root/"observations.json"
        batch.write_bytes(encode(cases))
        report = propose(batch, digest(read(batch)), root/"output")
        reference = Path("records/e30/learning")
        for file in ("support.json", "validation.json", "policy.json"):
            actual = decode(read(root/"output"/file))
            expected = decode(read(reference/file))
            if file == "policy.json":
                # The synthetic installation uses refreshed ledgers and its own inventory commitment.
                require(actual.pop("sources") == [digest(read(batch))], "source drift")
                expected.pop("sources")
            require(actual == expected, "learning drift")
        print("PASS", len(cases), "paired orders", report["pairs"], "fields. Same support, scores and rules.")
        print("Installation job only:", report["audit_ns"], "replay ns,", report["fit_ns"], "fit ns,",
              report["extra_inferences"], "new model calls. No promotion.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("held", nargs=3, type=Path)
    qualify(cli.parse_args().held)
