#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
corpus=$(realpath "${1:?expected cases.csv}")
native=$(realpath "${2:?expected lwbgt_benchmark executable}")
out=$(realpath -m "${3:?expected report directory}")
fixture=$(realpath "${4:?expected fixture CSV from validation}")
mkdir -p "$out"
cpu=$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')
nodebench=(taskset -c "$cpu" node --expose-gc)
"${nodebench[@]}" js/tests/benchmark.mjs "$corpus" > "$out/wasm.json"
for rows in 1 1000 10000 35976; do
    limit=$((rows + 1))
    scale=5
    source=$corpus
    if [[ $rows == 1 ]]; then
        scale=10000
        source=$fixture  # First row is the same Singapore input as the JS scalar benchmark.
    fi
    head -n "$limit" "$source" > "$out/native-input.csv"
    /usr/bin/time -f '%M' -o "$out/native-$rows-peak-rss-kib.txt" \
        "$native" "$out/native-input.csv" "$scale" > "$out/native-$rows.json"
done
rm "$out/native-input.csv"
