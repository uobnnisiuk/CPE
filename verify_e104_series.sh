#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
./verify_e103_series.sh
area=$(mktemp -d)
trap 'rm -rf -- "$area"' EXIT
echo cpe-e104-v1
git archive refs/tags/cpe-e104-v1 | tar -xf - -C "$area"
cd "$area"
python3 -B studio_evidence.py check examples/e104 records/e104
python3 -B study_freedom.py records/e104 | diff - records/e104/comparison.json
python3 -B study_redesign.py records/e104 | diff - records/e104/curve.json
python3 -B challenge_revision.py e104 | diff - records/e104/challenges.json
python3 -B study_e104_series.py | diff - records/e104/series.json
