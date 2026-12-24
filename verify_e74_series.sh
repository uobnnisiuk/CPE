#!/usr/bin/env bash
# Recheck the published series using its own trusted sources and receipts, offline.
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
area=$(mktemp -d)
trap 'rm -rf -- "$area"' EXIT
for epoch in {69..74}; do
    tag=cpe-e$epoch-v1
    echo "$tag"
    mkdir "$area/$epoch"
    git archive "refs/tags/$tag" | tar -xf - -C "$area/$epoch"
    (
        cd "$area/$epoch"
        cohorts=("e$epoch")
        if (( epoch != 72 )); then cohorts+=("e${epoch}x"); fi
        for era in "${cohorts[@]}"; do
            evidence="records/$era"
            python3 -B studio_evidence.py check "examples/$era" "$evidence"
            python3 -B study_freedom.py "$evidence" | diff - "$evidence/comparison.json"
            python3 -B challenge_workspace.py "$era" | diff - "$evidence/challenges.json"
            python3 -B audit_lineage.py "$era" | diff - "$evidence/lineage.json"
        done
        case "$epoch" in
            69) python3 -B trace_actions.py e69 | diff - records/e69/actions.json ;;
            70) python3 -B audit_e70.py | diff - records/e70/actions.json ;;
            73) python3 -B quarantine_e73.py | diff - records/e73y/accounting.json ;;
        esac
        if (( epoch == 69 || epoch >= 73 )); then
            python3 -B "study_e$epoch.py" | diff - "records/e$epoch/cycle.json"
        fi
    )
done
echo 'Public receipts replayed. Private graders and review ballots are separate.'
