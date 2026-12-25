#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
./verify_e105_series.sh
area=$(mktemp -d)
trap 'rm -rf -- "$area"' EXIT
echo cpe-e106-v1
git archive refs/tags/cpe-e106-v1 | tar -xf - -C "$area"
cd "$area"
python3 -B studio_evidence.py check examples/e106 records/e106
python3 -B study_freedom.py records/e106 | diff - records/e106/comparison.json
python3 -B study_redesign.py records/e106 | diff - records/e106/curve.json
python3 -B challenge_revision.py e106 | diff - records/e106/challenges.json
python3 -B study_calls.py records/e106 | diff - records/e106/calls.json
python3 -B study_e106_series.py | diff - records/e106/series.json
python3 -B study_e106_names.py | diff - records/e106/names.json
