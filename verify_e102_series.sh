#!/usr/bin/env bash
# Verify with the actual controller used to make each product, including rollback.
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
area=$(mktemp -d)
trap 'rm -rf -- "$area"' EXIT
for epoch in 99 100 101 102; do
    era="e$epoch"
    tag="cpe-$era-v1"
    if [[ $epoch == 99 ]]; then tag=cpe-e99-v2; fi
    echo "$tag"
    mkdir "$area/$era"
    git archive "refs/tags/$tag" | tar -xf - -C "$area/$era"
    (
        cd "$area/$era"
        if [[ $epoch == 99 ]]; then
            python3 -B verify_e99_compat.py | diff - records/e99/compat/replay.json
            exit
        fi
        evidence="records/$era"
        python3 -B studio_evidence.py check "examples/$era" "$evidence"
        python3 -B study_freedom.py "$evidence" | diff - "$evidence/comparison.json"
        python3 -B study_redesign.py "$evidence" | diff - "$evidence/curve.json"
        python3 -B challenge_revision.py "$era" | diff - "$evidence/challenges.json"
        if [[ $epoch == 101 ]]; then python3 -B study_calls.py "$evidence" | diff - "$evidence/calls.json"; fi
        if [[ $epoch == 102 ]]; then python3 -B study_e102_series.py | diff - "$evidence/series.json"; fi
    )
done
