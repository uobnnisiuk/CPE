#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
./verify_e119_series.sh
area=$(mktemp -d)
trap 'rm -rf -- "$area"' EXIT
echo cpe-e120-v1
git archive refs/tags/cpe-e120-v1 | tar -xf - -C "$area"
cd "$area"
python3 -B revalidate_e120.py | diff -u records/e120/public.json -
python3 -B -m unittest discover -s tests -p 'test_e120_linked_limit.py'
