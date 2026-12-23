"""Cross-version compatibility test using installed CLI routes and fixed external acceptance."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from audit_e13 import check_cli
from audit_e6 import freeze
from cpe.plant import audit, decode, digest, encode, read, require
import grade_e10
import grade_e14
import grade_e15
import grade_e16

ROOT = Path(__file__).resolve().parent


def issue(work, exam, name, request, attachment, expected):
    def command(action):
        args = [sys.executable, "-B", "-m", "cpe.orders", action, name,
                "--request", request, "--attachment", str(attachment)]
        return decode(subprocess.check_output(args, cwd=work, env={"PYTHONPATH": str(ROOT)}))
    created = command("submit")
    proof = command("verify")
    path = work/".cpe"/"runs"/name
    bundle = read(path/"delivery.zip")
    require(created["status"] == "Delivered" and proof["status"] == "Verified"
            and digest(bundle) == created["sha256"] == proof["package"] == audit(path)["delivery.zip"]
            and bundle == read(expected/"products"/(name+".zip"))
            and exam.check(name, attachment, request, bundle), "integration mismatch")
    return dict(package=proof["package"], products=proof["artifacts"],
                calls=created["calls"], first=created["first_pass"])


def check(work):
    rows = {}
    for era, exam in (("e14", grade_e14), ("e15", grade_e15), ("e16", grade_e16)):
        for name, request in exam.ORDERS.items():
            attachment = exam.PUBLIC/(name+(".csv" if era == "e14" else ".zip"))
            expected = ROOT/"records"/era
            if era == "e16":
                expected /= "final"
            rows[name] = issue(work, exam, name, request, attachment, expected)
    require(len(rows) == 10, "missing job")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--held", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        receipts = encode(check(Path(tmp)))
    if args.check:
        require(receipts == read(ROOT/"records/e16/regression/cli.json"), "release drift")
        print("PASS ten complete CLI orders, verified and independently accepted")
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            check_cli(work, args.held, freeze(work, grade_e10.BASE).worker,
                      {"depot": "4307490311be4d7836b0feae9bf2f1075f1d08f823a230e312bed2da807bada5"},
                      archive=ROOT/"records/e16/regression/generation.zip",
                      revision="a752407074aa39cbc4f3a826b20c3b5ebd554d2f")
    else:
        sys.stdout.buffer.write(receipts)
