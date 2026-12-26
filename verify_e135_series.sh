#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
./verify_e134_series.sh
python3 -B verify_modeling.py e135
