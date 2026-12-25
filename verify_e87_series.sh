#!/usr/bin/env bash
# Offline, public subset. Use the source and measurement code at the producing tag.
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
area=$(mktemp -d)
trap 'rm -rf -- "$area"' EXIT
for epoch in {82..87}; do
    tag=cpe-e$epoch-v1
    echo "$tag"
    mkdir "$area/$epoch"
    git archive "refs/tags/$tag" | tar -xf - -C "$area/$epoch"
    (
        cd "$area/$epoch"
        cohorts=("e$epoch")
        if ((epoch >= 86)); then cohorts+=("e${epoch}x"); fi
        for era in "${cohorts[@]}"; do
            evidence="records/$era"
            python3 -B studio_evidence.py check "examples/$era" "$evidence"
            python3 -B study_freedom.py "$evidence" | diff - "$evidence/comparison.json"
            python3 -B challenge_workspace.py "$era" | diff - "$evidence/challenges.json"
            python3 -B audit_lineage.py "$era" | diff - "$evidence/lineage.json"
            case $epoch in
                82) python3 -B study_readings.py | diff - "$evidence/readings.json";;
                83) python3 -B study_length.py | diff - "$evidence/length.json";;
                84) python3 -B study_pieces.py | diff - "$evidence/curve.json";;
                85) python3 -B study_exhibit.py | diff - "$evidence/exhibit.json";;
                86|87) python3 -B study_pieces.py "$evidence" | diff - "$evidence/curve.json";;
            esac
        done
        if ((epoch == 86)); then
            python3 -B study_weave.py | diff - records/e86/weave.json
        elif ((epoch == 87)); then
            python3 -B study_recovery.py | diff - records/e87/recovery.json
        fi
    )
done
echo "Public replay complete. Private examinations, votes and diagnostics require the separate archive."
