#!/bin/sh
# Run in a trusted checkout with full history. No switch or writes to the source tree.
set -eu
test "$#" -eq 3 || { echo 'usage: sh e3_reproduce.sh NEW_DIR SOURCE_ZIP CANDIDATE_REF' >&2; exit 2; }
export LC_ALL=C.UTF-8
work=$1
source=$2
candidate=$(git rev-parse "$3^{commit}")
base=$(git rev-parse 'cpe-e2-v1^{commit}')
test "$base" = 8540af12ef5909913fca28aa7a46982e8c1b91e7
python3 -I -B compare_e3.py "$work" "$source" "$candidate"
for run in candidate rollback; do
    ref=$base
    if test "$run" = candidate; then ref=$candidate; fi
    target=$work/$run
    mkdir "$target"
    git archive "$ref" > "$work/$run.tar"
    tar xf "$work/$run.tar" -C "$target"
    cp "$source" "$target/source.zip"
    (
        cd "$target"
        echo "$run $ref"
        sh e2_reproduce.sh source.zip
        for lot in maintenance expense; do
            cmp ".cpe/runs/$lot/delivery.zip" "records/e2/runs/$lot/delivery.zip"
        done
        echo "PASS both deliveries identical to E2"
    ) > "$work/results/$run.log" 2>&1 || { tail -30 "$work/results/$run.log"; exit 1; }
    tail -2 "$work/results/$run.log"
done
for run in maintenance expense unsupported ops-coverage; do
    cp -R "$work/candidate/.cpe/runs/$run" "$work/results/runs/"
done
python3 -I -B verify.py "$work/results/runs/ops-coverage" examples/ops.json examples/ops.gold.json
python3 -I -B audit_e3.py "$work/results"
