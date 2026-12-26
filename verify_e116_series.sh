#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
./verify_e115_series.sh
python3 -B verify_reinvestment.py e116
