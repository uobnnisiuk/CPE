#!/usr/bin/env bash
# Each order is reverified using the sources pinned by its own research tag.
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
area=$(mktemp -d)
trap 'rm -rf -- "$area"' EXIT
for epoch in 87 88 89 90 91; do
    tag=cpe-e$epoch-v1
    echo "$tag"
    mkdir "$area/$epoch"
    git archive "refs/tags/$tag" | tar -xf - -C "$area/$epoch"
    (
        cd "$area/$epoch"
        for era in "e$epoch" "e${epoch}x"; do
            if [[ $era == e90x || $era == e91x ]]; then continue; fi
            evidence="records/$era"
            python3 -B studio_evidence.py check "examples/$era" "$evidence"
            python3 -B study_freedom.py "$evidence" | diff - "$evidence/comparison.json"
            python3 -B challenge_workspace.py "$era" | diff - "$evidence/challenges.json"
            python3 -B audit_lineage.py "$era" | diff - "$evidence/lineage.json"
            python3 -B study_pieces.py "$evidence" | diff - "$evidence/curve.json"
        done
        case "$epoch" in
            87) python3 -B study_recovery.py | diff - records/e87/recovery.json;;
            88) python3 -B study_frontier.py | diff - records/e88/frontier.json;;
            89) python3 -B study_amend.py | diff - records/e89/amend.json;;
            90) python3 -B study_reach.py | diff - records/e90/reach.json
                python3 -B study_e90_format.py | diff - records/e90/format.json;;
            91) python3 -B study_e91.py | diff - records/e91/reach.json
                python3 -B cross_e91.py;;
        esac
    )
done
echo "Public replay complete. Private examinations, votes and diagnostics require the separate archive."
