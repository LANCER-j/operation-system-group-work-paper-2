#!/usr/bin/env bash
# Reproduce the five conditions without the historical machine-specific controller.
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
[[ $# == 1 ]] || { echo 'Usage: bash experiment/run_thread_sweep.sh NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
[[ ! -e "$1" ]] || { echo 'Output already exists; refusing to overwrite.' >&2; exit 2; }
mkdir -p -- "$1"
OUT=$(cd -- "$1" && pwd -P)
cd -- "$ROOT"
printf '%s\n' 'New sweep: ULE; 3 repeats per condition; order 16,1,4,80,40; all other runner defaults fixed.' > "$OUT/protocol.txt"
sha256sum experiment/run_experiment.py experiment/fibo.c experiment/trace_cpu.py > "$OUT/source-hashes.txt"
uname -a > "$OUT/kernel.txt"
for threads in 16 1 4 80 40; do
  sudo python3 experiment/run_experiment.py --scheduler ule --threads "$threads" --runs 3 \
    --output "$OUT/threads-$threads" 2>&1 | tee "$OUT/threads-$threads-console.log"
done
python3 experiment/analyze_thread_sweep.py "$OUT" --project "$ROOT"
