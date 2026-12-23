"""Inspect E5 records in a trusted clone with full history. No inference or held tests."""
from pathlib import Path
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
import tarfile

from audit_e4 import check, h
from audit_e5 import review, compare, ROOT
from compare_e5 import BASE
from rescore_e5 import restore

CANDIDATE = "b43e0cc5b63ce319d17f528e0bfd7a3ced699d6e"


def replay(arm, ref):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        archive = root/"code.tar"
        subprocess.run(["git", "archive", "--output", archive, ref, "cpe"], check=True)
        with tarfile.open(archive) as z:
            z.extractall(root, filter="data")
        for suite in (("release",) if arm == "release" else ("known", "final")):
            data = ROOT/suite if arm == "release" else ROOT/suite/arm
            checkout = root/".cpe"
            runs = checkout/"runs"
            checkout.mkdir()
            restore(data/"ledgers.zip", runs)
            public = Path("examples/e4/main" if suite != "final" else "examples/e5/final")
            accepted = 0
            for run in sorted(runs.iterdir()):
                order = json.loads((run/"summary.json").read_bytes())
                task = order["task"]
                path = (public/(task+".json")).resolve()
                check(path.parent == public.resolve(), "wrong input")
                inputs = json.loads((run/"g1.json").read_bytes())["inputs"]
                for name, pin in inputs.items():
                    src = path if name == "order" else root/"cpe"/name
                    check(src == path or src.resolve().is_relative_to(root/"cpe"), "source path")
                    check(h(src.read_bytes()) == pin, "source revision")
                proc = subprocess.run([sys.executable, "-B", "-m", "cpe.generative", "verify", run.name,
                                       "--attachment", path], cwd=root, env={}, capture_output=True)
                result = json.loads(proc.stdout)
                if order["status"] == "Delivered":
                    check(proc.returncode == 0 and result == dict(status="Verified", run=run.name,
                            package=h((run/"delivery.zip").read_bytes())), "public delivery replay")
                    if arm == "release":
                        score = json.loads((data/"scores.json").read_bytes())[run.name]
                        check(h((run/"manifest.json").read_bytes()) == score["manifest"]
                              and result == json.loads((data/"verified.json").read_bytes())
                              and result["package"] == h((data/"delivery.zip").read_bytes())
                              and score["accepted"] and not score["first"] and order["repairs"] == 1
                              and json.loads((run/"g2.json").read_bytes())["quality_loop"] == "e5",
                              "default CLI repair")
                    accepted += 1
                else:
                    check(proc.returncode == 2 and result["status"] == "Blocked", "unexpected release")
            print(suite, arm, "verified packages", accepted, "other orders denied")
            checkout.rename(root/suite)


if __name__ == "__main__":
    review("direct")
    compare(None)
    replay("e4", BASE)
    replay("e5", CANDIDATE)
    replay("release", "7f9b9b6041d9a78fbe0649a089240ad52674fce0")
    print("PASS archived controls, costs, public quality transitions and dispatch replays")
