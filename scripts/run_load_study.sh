#!/bin/bash
# Load study: {baseline, int8, semantic_cache} x concurrency {1,4,8}.
# Restarts the server for every cell so the semantic cache starts empty each time.
set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PY:-.venv/bin/python}"
MODEL="${MODEL:-facebook/opt-350m}"
THRESHOLD="${THRESHOLD:-0.90}"
CONCURRENCY="${CONCURRENCY:-1 4 8}"
PORT="${PORT:-8000}"
OUT="${OUT:-Results/raw}"

run_cell() {
    local regime=$1 conc=$2 quant=$3 cache=$4
    MODEL_NAME="$MODEL" QUANTIZE="$quant" SEMANTIC_CACHE_THRESHOLD="$cache" \
        "$PY" -m uvicorn serving.app:app --port "$PORT" --log-level warning &
    local pid=$!
    trap "kill $pid 2>/dev/null" EXIT
    until curl -sf "http://127.0.0.1:$PORT/health" >/dev/null; do
        kill -0 $pid 2>/dev/null || { echo "server failed to start"; exit 1; }
        sleep 1
    done
    "$PY" -m benchmarks.load_test --regime "$regime" --concurrency "$conc" \
        --url "http://127.0.0.1:$PORT" --out "$OUT/load_${regime}_c${conc}.json"
    kill $pid && wait $pid 2>/dev/null || true
}

for c in $CONCURRENCY; do
    run_cell baseline "$c" none ""
    run_cell int8 "$c" int8 ""
    run_cell semantic_cache "$c" none "$THRESHOLD"
done
