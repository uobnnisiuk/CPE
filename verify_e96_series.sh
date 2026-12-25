#!/usr/bin/env bash
# Each order is reverified using the sources pinned by its own research tag.
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
area=$(mktemp -d)
trap 'rm -rf -- "$area"' EXIT
for epoch in 91 92 93 94 95 96; do
    tag=cpe-e$epoch-v1
    echo "$tag"
    mkdir "$area/$epoch"
    git archive "refs/tags/$tag" | tar -xf - -C "$area/$epoch"
    (
        cd "$area/$epoch"
        era=e$epoch
        evidence="records/$era"
        python3 -B studio_evidence.py check "examples/$era" "$evidence"
        python3 -B study_freedom.py "$evidence" | diff - "$evidence/comparison.json"
        python3 -B challenge_workspace.py "$era" | diff - "$evidence/challenges.json"
        python3 -B audit_lineage.py "$era" | diff - "$evidence/lineage.json"
        case "$epoch" in
            91|93|95) python3 -B study_pieces.py "$evidence" | diff - "$evidence/curve.json";;
            92|94|96) python3 -B study_library.py "$evidence" | diff - "$evidence/curve.json";;
        esac
        if [[ $epoch == 94 ]]; then
            python3 -B study_projection.py "$evidence" | diff - "$evidence/projection.json"
        fi
        if [[ $epoch == 91 ]]; then
            python3 -B study_e91.py | diff - records/e91/reach.json
            python3 -B cross_e91.py
        fi
    )
done
python3 -B study_e95_series.py 96 | diff - records/e96/series.json
echo "Public replay complete. Private examinations, votes and diagnostics require the separate archive."
