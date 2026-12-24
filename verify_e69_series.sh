#!/usr/bin/env bash
# Replay only trusted local snapshots. Does not fetch code or start a model.
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
area=$(mktemp -d)
trap 'rm -rf -- "$area"' EXIT
for epoch in {63..69}; do
    tag=cpe-e$epoch-v1
    if (( epoch == 64 )); then tag=cpe-e64-study-v1; fi
    echo "$tag"
    mkdir "$area/$epoch"
    git archive "refs/tags/$tag" | tar -xf - -C "$area/$epoch"
    (
        cd "$area/$epoch"
        cohorts=("e$epoch")
        if (( epoch >= 67 )); then cohorts+=("e$epoch"x); fi
        for era in "${cohorts[@]}"; do
            evidence="records/$era"
            python3 -B studio_evidence.py check "examples/$era" "$evidence"
            python3 -B study_freedom.py "$evidence" | diff - "$evidence/comparison.json"
            python3 -B challenge_workspace.py "$era" | diff - "$evidence/challenges.json"
            if (( epoch > 63 )); then
                python3 -B audit_lineage.py "$era" | diff - "$evidence/lineage.json"
            fi
        done
        case "$epoch" in
            63) python3 -B check_e63_tables.py | diff - records/e63/recount.json ;;
            66|68) python3 -B "check_e${epoch}_sources.py" | diff - "records/e$epoch/recount.json" ;;
        esac
        if (( epoch >= 67 )); then
            python3 -B learn_impasse.py | diff - cpe/studio/impasse.json
            python3 -B trace_actions.py "e$epoch" | diff - "records/e$epoch/actions.json"
        fi
        if (( epoch == 63 || epoch == 66 || epoch >= 68 )); then
            python3 -B "study_e$epoch.py" | diff - "records/e$epoch/cycle.json"
        fi
    )
done
echo 'Public receipts replayed. Private graders and review ballots are separate.'
