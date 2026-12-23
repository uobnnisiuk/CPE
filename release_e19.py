"""Separate CLI qualification across all orders introduced from E14 to E19."""
import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from audit_e6 import freeze
from audit_e13 import check_cli
from cpe.plant import encode, read, require
import grade_e10
import grade_e17
import grade_e18
import grade_e18b
import grade_e19
from release_e16 import ROOT, check, issue

RESULTS = ROOT/"records/e19/regression"


def qualification(work):
    rows = check(work)
    for exam, path in ((grade_e17, "e17"), (grade_e18, "e18/repeat"),
                       (grade_e18b, "e18/confirm"), (grade_e19, "e19/final")):
        for name, request in exam.ORDERS.items():
            attachment, = exam.PUBLIC.glob(name+".*")
            rows[name] = issue(work, exam, name, request, attachment, ROOT/"records"/path)
    require(len(rows) == 24 and all(item["first"] for item in rows.values()), "incomplete acceptance")
    return encode(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--held", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        receipts = qualification(work)
        if args.check:
            require(receipts == read(RESULTS/"cli.json"), "CLI receipts")
            print("PASS 24 separate CLI orders, verified, byte-identical and independently accepted")
            check_cli(work, args.held, freeze(work, grade_e10.BASE).worker,
                      {"depot": "4307490311be4d7836b0feae9bf2f1075f1d08f823a230e312bed2da807bada5"},
                      archive=RESULTS/"generation.zip",
                      revision="139ca015d8f1a529f8e019f8d1c5e0a0526f4c99")
        else:
            sys.stdout.buffer.write(receipts)
