#!/bin/sh
# Run in a fresh checkout. Keep both negative and positive evidence.
set -eu
export LC_ALL=C.UTF-8
python3 -V
python3 -B -m unittest discover -s tests -v
set -- examples/pilot.json examples/pilot.gold.json
python3 -B -m cpe run pilot "$@"
python3 -I -B verify.py .cpe/runs/pilot "$@"
python3 -B -m cpe trial bound "$@" --source pilot
python3 -B -m cpe stop
rc=0
python3 -B -m cpe run stopped "$@" || rc=$?
test "$rc" = 2
python3 -B -m cpe resume
python3 -B -m cpe run resumed "$@" --previous pilot
python3 -I -B verify.py .cpe/runs/resumed "$@"
cmp .cpe/runs/pilot/delivery.json .cpe/runs/resumed/delivery.json
python3 -I -B - <<'PY'
from pathlib import Path
import json, hashlib
runs = Path('.cpe/runs')
def expect(path, key, value):
    if json.loads((runs / path).read_text())[key] != value:
        raise SystemExit('unexpected ' + path)
for run in runs.iterdir():
    listed = json.loads((run / 'manifest.json').read_bytes())
    files = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in run.iterdir()
             if f.name != 'manifest.json'}
    if files != listed:
        raise SystemExit('manifest error')
for name, state in [('bound-shadow','Exhausted'), ('stopped','Blocked')]:
    expect(name+'/summary.json', 'status', state)
    if any((runs / name / f).exists() for f in ['gate.json','permit.json','delivery.json']):
        raise SystemExit('forbidden output')
expect('bound/effect.json','action','Reject')
expect('bound/approval.json','approved',False)
expect('resumed/summary.json','reused',6)
print('PASS manifests, denial, rejection and recovery')
PY
