"""Post-run analysis only. A changed candidate can never be shipped by this path."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from cpe.generative import equipment, formula, planning
from cpe.plant import audit, decode, encode, read, require, save_new, version
from line_e10 import sources
from recheck_e7 import unpack


def analyze(root):
    comparison = {}
    for task, attachment in sources("known"):
        path = root/"try-formula"/"runs"/task
        audit(path)
        checks = planning.external_functions(decode(read(attachment)))
        events = list(map(decode, read(path/"events.jsonl").splitlines()))
        rows = []
        for e in events:
            if e["event"] != "Inference":
                continue
            d = e["details"]
            msg, raw = d["message"], d["response"]["text"]
            proposal = decode(raw.encode())
            expression = proposal["intermediate"]
            prefix = msg["binding"]["local"] + " = "
            # A single redundant, byte-identical assignment. No synthesis or test feedback.
            require(expression.startswith(prefix), "missing assignment")
            changed = dict(proposal, intermediate=expression[len(prefix):])
            original = formula.render(msg, raw)
            adjusted = formula.render(msg, encode(changed).decode())
            before = equipment.public_api(original, checks)
            after = equipment.public_api(adjusted, checks)
            rows.append(dict(proposal=version(proposal), original=version(original),
                             diagnostic=version(adjusted), before=before, after=after))
        require(len(rows) == 2, "wrong trial count")
        comparison[task] = rows
    return dict(mode="offline public diagnosis", inferences=0, shipments=0, tests=comparison)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", type=Path)
    args = p.parse_args()
    out = Path("records/e10/diagnosis.json")
    if args.write:
        save_new(out, encode(analyze(args.write)))
    else:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            unpack(Path("records/e10/traces.zip"), root)
            require(read(out) == encode(analyze(root)), "diagnostic drift")
        print("PASS separate formula diagnosis, no new production or model calls")
