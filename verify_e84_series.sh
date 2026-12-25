#!/usr/bin/env bash
# Recheck the published series using its own trusted sources and receipts, offline.
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
area=$(mktemp -d)
trap 'rm -rf -- "$area"' EXIT
for epoch in {81..84}; do
    tag=cpe-e$epoch-v1
    echo "$tag"
    mkdir "$area/$epoch"
    git archive "refs/tags/$tag" | tar -xf - -C "$area/$epoch"
    (
        cd "$area/$epoch"
        cohorts=("e$epoch")
        for era in "${cohorts[@]}"; do
            evidence="records/$era"
            python3 -B studio_evidence.py check "examples/$era" "$evidence"
            python3 -B study_freedom.py "$evidence" | diff - "$evidence/comparison.json"
            python3 -B challenge_workspace.py "$era" | diff - "$evidence/challenges.json"
            python3 -B audit_lineage.py "$era" | diff - "$evidence/lineage.json"
            if (( epoch == 82 )); then
                python3 -B study_readings.py | diff - "$evidence/readings.json"
            elif (( epoch == 83 )); then
                python3 -B study_length.py | diff - "$evidence/length.json"
            elif (( epoch == 84 )); then
                python3 -B study_pieces.py | diff - "$evidence/curve.json"
            else
                python3 -B study_discovery.py "$era" | diff - "$evidence/discovery.json"
            fi
        done
    )
done
echo 'Public receipts replayed. Private graders and review ballots are separate.'
