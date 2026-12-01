#!/bin/bash
# Render every shot (each in a fresh process). Skips frames that already exist, so it can resume.
cd "$(dirname "$0")/.."
export PCT=${PCT:-40} SAMPLES=${SAMPLES:-8}
for s in ${@:-01a 01b 02a 02b 02c 03 04a 04b 04c 05 06 07a 07b 07c 08a 08b 09a 09b 10 11}; do
  t0=$(date +%s)
  .venv/bin/python scripts/shots.py "$s" > "renders/log_$s.txt" 2>&1
  n=$(ls renders/shots/$s 2>/dev/null | wc -l)
  echo "$(date +%H:%M:%S) shot $s done: $n frames in $(( $(date +%s) - t0 ))s"
done
echo ALL_DONE
