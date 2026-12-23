"""Run one predeclared arm. The trusted operator supplies the assessment path."""
import argparse
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns

from audit_e6 import freeze
from cpe.plant import digest, encode, read, require, save_new, version

ORDERS = {30: "observatory staff interview study",
          29: "translation craft travellers editorial exhibition",
          28: "archive wetland school cinema garden",
          27: "museum radio orchard library theatre festival"}
PINS = {30: "6b55184a8fcd2a4762c11df663efcc6518b6c49b54c87cbba70b260949b8312f",
        29: "7b77778c31654e397705f3fb6145cb23a6fcd449b588a7951294d030176bca40",
        28: "0fe62946d2e5e7d1e09d1cbf588316f72ffb858315b1505349c4e12a1afafb9d",
        27: "6a26fbdbea6dee0a515345ebb7895234c3977bfe82b1540b77840585527af26a"}


def installed(era, mode):
    if mode == "selected":
        return dict(mode=mode, policy=Path("records/e30/learning/policy.json"),
                    expected_policy="0565688bc284f3c574d80ec9a798d7b56a8fea8b4dcd5dd4e82c0dcfeeadb5b7")
    if mode == "revised":
        return dict(mode=mode, policy=Path("records/e29/learning/policy.json"),
                    expected_policy="6b7a8be4bdeafe3026543eb363bdeb1b24bff4b747ca8dbe062b50200f0914d8")
    if mode == "adaptive":
        return dict(mode=mode, policy=Path("records/e28/learning/policy.json"),
                    expected_policy="cb0fa932e80618f21b6e93f92cfd1c11bced182425ac12d1c55179c222bf9f36")
    return dict(mode=mode)


def run(era, mode, ref, output, review):
    require(not output.exists() and digest(read(review)) == PINS[era], "fresh arm with correct assessment")
    with TemporaryDirectory() as tmp:
        line = freeze(Path(tmp), ref)
        runtime = import_module(line.runtime.__package__.rsplit(".", 1)[0]+".evidence.runtime")
        plant = type(line.plant)(output)
        local = import_module(line.runtime.__package__+".llama").Local
        with local("q40") as device:
            result = dict(era=era, mode=mode, ref=ref, startup_ns=device.startup_ns, orders={})
            for name in ORDERS[era].split():
                src = Path(f"examples/e{era}/{name}.json")
                expected = digest(read(src))
                frozen = Path(f"examples/e{era}/approvals.txt")
                approved = dict(line.split() for line in frozen.read_text().splitlines())[name]
                require(approved == version(dict(pin=PINS[era], order=expected, key=name)), "review mismatch")
                start = monotonic_ns()
                row = runtime.submit(plant, name, src, device, **installed(era, mode),
                                     review_file=review, review_pin=PINS[era], review_key=name,
                                     expected_order=expected, expected_review=approved)
                result["orders"][name] = monotonic_ns()-start
                print(name, row["status"], row["reason"], row["calls"], flush=True)
        save_new(output/"times.json", encode(result))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("era", type=int, choices=ORDERS)
    p.add_argument("mode")
    p.add_argument("ref")
    p.add_argument("output", type=Path)
    p.add_argument("review", type=Path)
    run(**vars(p.parse_args()))
