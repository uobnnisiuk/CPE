#!/bin/sh
# Execute from a fresh checkout with the original input attachment (as $1).
set -eu
test "$#" -eq 1 || { echo 'usage: sh e2_reproduce.sh /path/to/source.zip' >&2; exit 2; }
export LC_ALL=C.UTF-8
python3 -V
sha256sum "$1"
python3 -B -m unittest discover -s tests -v
production() {
    python3 -B -m cpe.orders submit "$1" --request "$2" --attachment "$3" --policy '自動（CPEに一任）'
    python3 -B -m cpe.orders verify "$1" --request "$2" --attachment "$3"
}
production maintenance '添付資料をもとに設備保全日報、設備別停止集計、優先度付き保全作業票を作成してください。' "$1"
production expense '部門別に金額の合計をCSVで作成してください。' examples/expense.csv
rc=0
python3 -B -m cpe.orders submit unsupported --request '部門別に金額の中央値を予測してください。' --attachment examples/expense.csv || rc=$?
test "$rc" = 2
test ! -e .cpe/runs/unsupported/delivery.zip
test ! -e .cpe/runs/unsupported/permit.json
python3 -B -m cpe.orders review maintenance expense unsupported
for batch in pilot ops version next; do
  for strategy in title-first coverage; do
    name=$batch-$strategy
    set -- "examples/$batch.json" "examples/$batch.gold.json"
    python3 -B -m cpe run "$name" "$@" --strategy "$strategy"
    python3 -I -B verify.py ".cpe/runs/$name" "$@"
    cmp ".cpe/runs/$name/delivery.json" "records/e1/a-$batch/delivery.json"
  done
done
echo 'PASS E2 production, refusal and E1 byte comparisons'
