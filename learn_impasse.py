"""Offline IMP after E65 grading. Count unchanged runs and risks of public passes."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from study_freedom import summarize

OUTCOME = "1e7e927d906da838e0c5073c5804eea2e485b6f33ac210e51510c5ef09af7f7c"
AUDIT = "07f717d9de57664fd8e77c569e600f80fc9b5f5fbf8743b5d4c3ce5c29942406"


def extract():
    root = Path("records/e65")
    results, audit = read(root/"results.json"), read(root/"versions.json")
    require(digest(results) == OUTCOME and digest(audit) == AUDIT, "changed grades")
    arms, versions = decode(results)["arms"], decode(audit)
    study = summarize(root)
    equipment = set()
    unchanged = repeats = regressions = rejected = 0
    for mode in study["totals"]:
        with ZipFile(root/(mode+".zip")) as archive:
            for key, group in versions.items():
                path = key+"/runs/job/"
                goal = decode(archive.read(path+"objective.json"))
                equipment.add(version([goal["installation"], goal["limits"]]))
                work = decode(archive.read(path+"g3.json"))["material"]
                ws = work["workspace"]
                rows = group[mode]["versions"]
                for row, receipt in zip(rows, ws["versions"], strict=True):
                    product = ws["shelf"][receipt["name"]]
                    require(version(product) == receipt["digest"] == row["candidate"]
                            and receipt["check"]["verdict"] == row["public"], "draft mismatch")
                run = study["orders"][key][mode]
                for field, row in (("first", rows[0]), ("current", rows[-1])):
                    grade = arms[mode][key]["grades"][field]
                    require(version(work[field]) == row["candidate"]
                            and digest(work[field].encode()) == grade["product"]
                            and (row["closed"] == "Pass") == run[field], "grade mismatch")
                if run["delivered"] or run["current"] is not False:
                    continue
                if len(rows) > 1 and run["changed"] is False and all(
                        r == rows[0] and r["public"] == r["closed"] == "Fail" for r in rows):
                    unchanged += 1
                    repeats += len(rows) - 1
                rejected += sum(r["public"] == "Pass" and r["closed"] == "Fail" for r in rows)
                regressions += sum(a["public"] == "Pass" and b["public"] == b["closed"] == "Fail"
                                   for a, b in zip(rows, rows[1:]))
    require(len(equipment) == 1, "mixed equipment")
    return dict(schema="studio.impasse/1", equipment=equipment.pop(), outcome=digest(results),
                unchanged_failures=unchanged, failed_repeats=repeats,
                public_regressions=regressions, rejected_public_passes=rejected)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(extract()))
