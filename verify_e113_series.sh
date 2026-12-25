#!/usr/bin/env bash
# Check each campaign with the controller that actually made its products.
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
./verify_e112_series.sh
python3 -B - <<'PY'
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

era = "e113"
print("cpe-"+era+"-v1", flush=True)
with TemporaryDirectory() as tmp:
    data = run(["git","archive","refs/tags/cpe-"+era+"-v1"], check=True, capture_output=True).stdout
    run(["tar","-xf","-"], input=data, cwd=tmp, check=True)
    root=Path(tmp)/"records"/era
    def verify(*args):
        return run(["python3","-B",*args],check=True,cwd=tmp,capture_output=True).stdout
    print(verify("studio_evidence.py","check","examples/"+era,root).decode().strip())
    for output, tool, arg in [
            ("comparison","study_freedom",root), ("curve","study_redesign",root),
            ("challenges","challenge_revision",era), ("workshop","study_workshop",era),
    ]:
        if verify(tool+".py",arg) != (root/(output+".json")).read_bytes():
            raise SystemExit(era+" changed "+output)
    if verify("study_inquiries.py",era) != (root/"inquiries.json").read_bytes():
        raise SystemExit("changed investigation")
    if verify("study_series107.py") != (root/"series.json").read_bytes():
        raise SystemExit("changed study")
PY
