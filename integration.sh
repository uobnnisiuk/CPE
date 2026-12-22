#!/bin/sh
# Requires local git history and both source revisions. Never checks out over the worktree.
set -eu
base=cpe-starter-v1
improved=b0144daa2196ddb85d01fa74535b29ccb73c29a2
test "$(git rev-parse "$base^{commit}")" = d73c7de8b86d1a585f8edbd266050370c17fef46
# Check all E1 paths at the E1 tag against the historical implementation. Allow additive
# products and fixtures outside that original set.
git ls-tree -r --name-only "$improved" -- cpe tests verify.py compare.py examples |
  while IFS= read -r file; do
    git diff --exit-code "$improved" cpe-e1-v1 -- "$file" || exit 1
  done
work=$(mktemp -d)
echo "Reproducing A, B and rollback A from archives using $(python3 -V)"
for step in baseline improved rollback; do
  ref=$base
  if test "$step" = improved; then ref=$improved; fi
  target="$work/$step"
  mkdir "$target"
  git archive "$ref" > "$work/$step.tar"
  tar xf "$work/$step.tar" -C "$target"
  git show "$improved:examples/ops.json" > "$target/examples/ops.json"
  git show "$improved:examples/ops.gold.json" > "$target/examples/ops.gold.json"
  echo "$step $(git rev-parse "$ref^{commit}")"
  (
    cd "$target"
    if test "$step" != rollback; then sh reproduce.sh; fi
    set -- examples/ops.json examples/ops.gold.json
    if test "$step" = improved; then
      python3 -B -m cpe run check "$@" --strategy coverage
    else
      python3 -B -m cpe run check "$@"
    fi
    python3 -I -B verify.py .cpe/runs/check "$@"
  )
  cmp records/operation/runs/ops/delivery.json "$target/.cpe/runs/check/delivery.json"
done
for lot in pilot ops version next; do
  for arm in a b; do
    python3 -I -B verify.py "records/e1/$arm-$lot" "examples/$lot.json" "examples/$lot.gold.json"
  done
  cmp "records/e1/a-$lot/delivery.json" "records/e1/b-$lot/delivery.json"
done
echo "PASS baseline, improved, rollback and all archived pairs"
echo "Isolated reproductions retained in the system temporary directory."
