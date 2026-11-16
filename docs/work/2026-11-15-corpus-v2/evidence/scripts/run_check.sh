#!/bin/bash
# Usage: run.sh NN  -- pre-check my notes for check-NN and, if clean, import the rows file.
set -e
S=/private/tmp/claude-502/-Users-hung-Desktop-Sem1-thesis/c1ec68cc-8dad-4aa8-9bb7-a80794d39b73/scratchpad
N=$1
C=$S/v2-sheets/check
python3 -I $S/v2tools/mkcheck.py $C/check-$N.md $S/v2notes/check-$N.txt
cd /Users/hung/Desktop/Sem1/thesis
DATASET_VERSION=v2 make workload-import IN=$C/check-$N.rows.jsonl MODEL=claude-opus-5-5 2>&1 | tail -n +2
