#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
./verify_e102_series.sh
area=$(mktemp -d)
trap 'rm -rf -- "$area"' EXIT
echo cpe-e103-v1
git archive refs/tags/cpe-e103-v1 | tar -xf - -C "$area"
cd "$area"
python3 -B studio_evidence.py check examples/e103 records/e103
python3 -B study_freedom.py records/e103 | diff - records/e103/comparison.json
python3 -B study_redesign.py records/e103 | diff - records/e103/curve.json
python3 -B challenge_revision.py e103 | diff - records/e103/challenges.json
python3 -B study_calls.py records/e103 | diff - records/e103/calls.json
python3 -B study_e102_series.py e103 | diff - records/e103/series.json
