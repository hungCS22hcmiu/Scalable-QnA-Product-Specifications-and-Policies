#!/bin/bash
# Usage: run.sh NN  -- pre-check my notes for write-NN and, if clean, import the rows file.
set -e
S=/private/tmp/claude-502/-Users-hung-Desktop-Sem1-thesis/b7bd4acf-b308-4fa8-bbb4-d4fe2b9a7a18/scratchpad
N=$1
W=$S/v2-sheets/write
EARLIER=$(ls $W/write-*.rows.jsonl 2>/dev/null | grep -v "write-$N.rows.jsonl" || true)
cd $S
python3 -I v2tools/mkwrite.py $W/write-$N.md v2notes/write-$N.txt $EARLIER
cd /Users/hung/Desktop/Sem1/thesis
DATASET_VERSION=v2 make workload-import IN=$W/write-$N.rows.jsonl MODEL=claude-opus-5-5 2>&1 | tail -n +2
