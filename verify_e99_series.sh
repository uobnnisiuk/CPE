#!/usr/bin/env bash
# Each order is reverified using the sources pinned by its own research tag.
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
area=$(mktemp -d)
trap 'rm -rf -- "$area"' EXIT
for epoch in 96 97 98 99; do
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
            98) python3 -B study_pieces.py "$evidence" | diff - "$evidence/curve.json";;
            96|97|99) python3 -B study_library.py "$evidence" | diff - "$evidence/curve.json";;
        esac
        if [[ $epoch == 97 ]]; then
            python3 -B study_prefix.py | diff - records/e97/prefix.json
        fi
        if [[ $epoch == 99 ]]; then
            python3 -B study_e99_series.py | diff - records/e99/series.json
        fi
    )
done
python3 -B verify_e99_compat.py | diff - records/e99/compat/replay.json
echo "Public replay complete. Private examinations, votes and diagnostics require the separate archive."
