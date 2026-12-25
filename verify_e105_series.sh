#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
./verify_e104_series.sh
area=$(mktemp -d)
trap 'rm -rf -- "$area"' EXIT
echo cpe-e105-v1
git archive refs/tags/cpe-e105-v1 | tar -xf - -C "$area"
cd "$area"
python3 -B studio_evidence.py check examples/e105 records/e105
python3 -B study_freedom.py records/e105 | diff - records/e105/comparison.json
python3 -B study_redesign.py records/e105 | diff - records/e105/curve.json
python3 -B challenge_revision.py e105 | diff - records/e105/challenges.json
python3 -B study_calls.py records/e105 | diff - records/e105/calls.json
python3 -B study_e105_series.py | diff - records/e105/series.json
