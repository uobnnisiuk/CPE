"""Check E39 front outcomes and exported products offline, with no model or live plant."""
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import grade_e38 as grader
from grade_papers import digest, parse, read, require

RECORDS = grader.ROOT/"records/e39"
COHORT = "677981fba4467d9de51779b1564f20fbb1675b8958573b850b1caaa570781dc7"
DELIVERIES = {("departures", True, False), ("scoreline", True, True)}


def products(keys):
    trials = parse(read(RECORDS/"summary.json"))["trials"]
    expected = {(key, installed, False) for key in keys for installed in (False, True)}
    expected.add(("scoreline", True, True))
    require(type(trials) is list and len(trials) == len(expected))
    accepted, manifests = {}, set()
    for row in trials:
        case = row["task"], row["installed"], row["equipment"]
        require(type(row["installed"]) is bool and type(row["equipment"]) is bool and case in expected)
        expected.remove(case)
        if case not in DELIVERIES:
            require(row.get("rejected_go") is True and row["status"] == "Draft"
                    and row["product"] is None and row["manifest"] is None)
            continue
        seal = row["manifest"]
        require(row["status"] == "Delivered" and type(seal) is str and re.fullmatch("[0-9a-f]{64}", seal)
                and seal not in manifests)
        manifests.add(seal)
        key = row["task"]
        blob = read(RECORDS/(key+".zip"))
        require(digest(blob) == row["product"])
        code = grader.solution(blob)
        canonical = BytesIO()
        with ZipFile(canonical, "w") as z:
            z.writestr(ZipInfo("solution.py"), code)
        require(blob == canonical.getvalue())
        accepted[key] = code
    require(not expected and len(accepted) == len(DELIVERIES)
            and {p.name for p in RECORDS.glob("*.zip")} == {k+".zip" for k in accepted})
    return accepted


def audit(private=None):
    manifest = read(grader.PUBLIC/"manifest.json")
    require(digest(manifest) == COHORT)
    cases = {c["key"]: c for c in parse(manifest)["orders"]}
    code = products(cases)
    if private is not None:
        require(private.is_dir() and not private.is_symlink())
    counts = dict(public=0, qa=0, private=0 if private is not None else None)
    worker = read(grader.ROOT/"cpe/generative/worker.py")
    require(digest(worker) == grader.WORKER)
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/"worker.py"
        path.write_bytes(worker)
        for key, case in cases.items():
            source, approval = (read(p/(key+".json")) for p in (grader.PUBLIC, grader.PUBLIC/"checks"))
            require(digest(source) == case["sha256"] and digest(approval) == case["assurance"])
            order, qa = parse(source), parse(approval)
            require(qa["contract"] == "examples/1" and qa["attachment"] == case["sha256"])
            api = order["interface"]
            sets = dict(public=api["tests"], qa=qa["policy"])
            require(len(sets["public"]) == 5 and len(sets["qa"]) == 12)
            function = dict(name=api["name"], args=api["args"], spec=api["spec"], uses=[])
            if private is not None:
                raw = read(private/(key+".json"))
                require(digest(raw) == case["grading"])
                function, suites = grader.criteria(order, qa, parse(raw), case["sha256"])
                require(len(suites[2]) == 40)
                sets["private"] = suites[2]
            if key in code:
                for name, tests in sets.items():
                    verdict = grader.check(path, True, code[key], [dict(function, tests=tests)])
                    require(verdict == ("Pass", len(tests)))
                    counts[name] += len(tests)
    return dict(trials=2*len(cases)+1, delivered=len(code), accepted=len(code), checks=counts)


if __name__ == "__main__":
    if len(sys.argv) > 2:
        sys.exit("usage: python3 -I -B audit_qualification.py [private/e38/exam]")
    try:
        print(json.dumps(audit(Path(sys.argv[1]) if len(sys.argv) == 2 else None), sort_keys=True))
    except Exception:
        sys.exit("E39 audit failed: check cohort, trial coverage, exported files and inspection results")
