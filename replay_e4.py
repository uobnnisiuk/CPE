"""From a trusted full clone, audit records and rerun public tests without a model."""
import json
from pathlib import Path
import subprocess
import sys
import tarfile
from zipfile import ZipFile
from tempfile import TemporaryDirectory

from audit_e4 import audit, check, h, ledgers, v
from grade_e4 import check as test_product, solution

ROOT = Path("records/e4")
MAIN = "61884021cdd9e3b400e868d6299011f3db8ab24d"
STUDY = "8aadba643a7aace256b2eb720ddf3d4714db2556"


def replay(name, pins):
    path = ROOT/name
    metrics = audit(path)
    check(metrics == json.loads((path/"summary.json").read_bytes()), "metrics")
    grade = json.loads((path/"scores.json").read_bytes())
    suite = "holdout" if name.startswith("holdout/") else "main"
    ref = MAIN if name == "main" else STUDY
    count = 0
    with TemporaryDirectory() as d:
        root = Path(d)
        archive = root/"source.tar"
        subprocess.run(["git", "archive", "--output", archive, ref, "cpe"], check=True)
        with tarfile.open(archive) as z:
            z.extractall(root, filter="data")
        for run, files in sorted(ledgers(path).items()):
            score = grade[run]
            task = score["task"]
            check(score["private_hash"] == pins.setdefault(task, score["private_hash"]), "held revision")
            if not score["delivered"]:
                continue
            count += 1
            source = (Path("examples/e4")/suite/(task+".json")).resolve()
            public = json.loads(source.read_bytes())["functions"]
            verdict, checked = test_product(solution(files["delivery.zip"]), public)
            check(verdict == score["public"] == "Pass" and checked == score["public_checked"], run)
            if run.startswith("a-"):
                continue
            target = root/".cpe"/"runs"/run
            target.mkdir(parents=True)
            for key, blob in files.items():
                check(Path(key).name == key and key not in (".", ".."), "ledger name")
                (target/key).write_bytes(blob)
            result = subprocess.check_output([sys.executable, "-B", "-m", "cpe.generative", "verify",
                                              run, "--attachment", source], cwd=root, env={})
            check(json.loads(result) == dict(run=run, package=h(files["delivery.zip"]),
                                             status="Verified"), run)
    print(name, len(grade), "orders,", count, "public delivery replays passed")
    return metrics


def supplemental(pins):
    """Separate CLI and capped L0 test. Never include either in trial metrics."""
    for section, filename, run in [("release", "failed.zip", "release"),
                                   ("release", "ledger.zip", "second"),
                                   ("fault", "ledger.zip", "short-completion")]:
        p = ROOT/section
        score = json.loads((p/"scores.json").read_bytes())[run]
        check(score["private_hash"] == pins[score["task"]], "supplementary held set")
        with ZipFile(p/filename) as z:
            files = {key.split("/")[1]: z.read(key) for key in z.namelist()
                     if key.startswith(run+"/") and key.count("/") == 1}
            check(len(files) == len(z.namelist()), "unexpected ledger")
        manifest = files.pop("manifest.json")
        check(h(manifest) == score["manifest"] and
              json.loads(manifest) == {k: h(b) for k, b in files.items()}, "supplementary manifest")
        stats = json.loads(files["summary.json"])
        source = Path("examples/e4/main")/(score["task"]+".json")
        check(stats["attachment"] == h(source.read_bytes()) and stats["status"] == score["status"],
              "supplementary order")
        if section == "fault":
            events = list(map(json.loads, files["events.jsonl"].splitlines()))
            gen = [e["details"] for e in events if e["event"] == "Inference"
                   and e["details"]["node"] != "plan"]
            error = next(e["details"]["result"]["errors"][0] for e in events if e["event"] == "Defect")
            check(gen[0]["response"]["limit"] and gen[0]["response"]["output"] == 2 and
                  error in gen[1]["message"]["text"] and stats["repairs"] == 1, "injected truncation")
        if run != "second":
            check(stats["status"] == "Exhausted" and not score["accepted"] and
                  {"delivery.zip", "gate.json", "permit.json"}.isdisjoint(files), "failed release")
            continue
        pkg = files["delivery.zip"]
        check(score["accepted"] and pkg == (p/"delivery.zip").read_bytes(), "CLI delivery")
        with TemporaryDirectory() as tmp:
            base = Path(tmp)/".cpe"/"runs"/run
            base.mkdir(parents=True)
            for key, blob in dict(files, **{"manifest.json": manifest}).items():
                check(Path(key).name == key and key not in (".", ".."), "file name")
                (base/key).write_bytes(blob)
            # Restore E4's source pins even when invoked from a later release.
            archive = Path(tmp)/"source.tar"
            subprocess.run(["git", "archive", "--output", archive, STUDY, "cpe"], check=True)
            with tarfile.open(archive) as z:
                z.extractall(tmp, filter="data")
            result = json.loads(subprocess.check_output(
                [sys.executable, "-B", "-m", "cpe.generative", "verify", run,
                 "--attachment", source.resolve()], cwd=tmp, env={}))
            check(result == json.loads((p/"verified.json").read_bytes()), "CLI replay")
    print("PASS supplementary CLI shipment, blocked output and two-token intervention")


def main():
    pins = {}
    replay("main", pins)
    discovery, holdout = [[replay(suite+"/"+m, pins)["B"] for m in ("prefix-v1", "bound-v2")]
                          for suite in ("discovery", "holdout")]
    replay("post", pins)
    supplemental(pins)
    check(v(pins) == "c38543dc37b694d55cf6fcfcc4227736d39663fd31f3784f19a0b6244cb6cc8a",
          "held set manifest")
    old, new = holdout
    adopt = (new["escaped"] <= old["escaped"] and new["accepted"] >= old["accepted"] and
             (new["accepted"] > old["accepted"] or new["elapsed_s"] <= .9*old["elapsed_s"]
              or discovery[0]["accepted"] < discovery[1]["accepted"]))
    print("PASS recorded measurements, public replays and held set hashes.")
    print("L1 decision", "bound-v2" if adopt else "prefix-v1")


if __name__ == "__main__":
    main()
