#!/bin/bash

set -e

MODEL="${MODEL:-facebook/opt-1.3b}"
PROMPTS="${PROMPTS:-data/prompts.jsonl}"
OUT_DIR="${OUT_DIR:-out}"
MAX_NEW_TOKENS="${MAX_NEW_TOKENS:-64}"
BATCH_SIZE="${BATCH_SIZE:-1}"
DTYPE="${DTYPE:-auto}"
DEVICE_MAP="${DEVICE_MAP:-auto}"
REDIS_URL="${REDIS_URL:-}"

# Auto-detect device_map if CUDA is available
if [ "$DEVICE_MAP" = "auto" ]; then
    python3 -c "import torch; exit(0 if torch.cuda.is_available() else 1)" 2>/dev/null && DEVICE_MAP="auto" || DEVICE_MAP="cpu"
fi

echo "==== Running Benchmarks ===="
echo "Model: $MODEL"
echo "Device: $DEVICE_MAP"
echo ""

# Ensure output directory exists
mkdir -p "$OUT_DIR"

BASE_METRICS="$OUT_DIR/baseline.json"
BASE_OUTPUTS="$OUT_DIR/baseline_outputs.json"
COLD_METRICS="$OUT_DIR/cached_cold.json"
COLD_OUTPUTS="$OUT_DIR/cached_cold_outputs.json"
WARM_METRICS="$OUT_DIR/cached_warm.json"
WARM_OUTPUTS="$OUT_DIR/cached_warm_outputs.json"

# Baseline
echo "==> Running baseline..."
python3 -m benchmarks.run_baseline \
    --model "$MODEL" \
    --prompts "$PROMPTS" \
    --metrics "$BASE_METRICS" \
    --outputs "$BASE_OUTPUTS" \
    --max-new-tokens "$MAX_NEW_TOKENS" \
    --batch-size "$BATCH_SIZE" \
    --dtype "$DTYPE" \
    --device-map "$DEVICE_MAP"

# Cached (cold)
echo ""
echo "==> Running cached (cold)..."
CACHED_CMD="python3 -m benchmarks.run_cached \
    --model \"$MODEL\" \
    --prompts \"$PROMPTS\" \
    --metrics \"$COLD_METRICS\" \
    --outputs \"$COLD_OUTPUTS\" \
    --max-new-tokens $MAX_NEW_TOKENS \
    --batch-size $BATCH_SIZE \
    --dtype $DTYPE \
    --device-map $DEVICE_MAP"
if [ -n "$REDIS_URL" ]; then
    CACHED_CMD="$CACHED_CMD --redis-url \"$REDIS_URL\""
fi
eval $CACHED_CMD

# Cached (warm)
echo ""
echo "==> Running cached (warm)..."
WARM_CMD="python3 -m benchmarks.run_cached \
    --model \"$MODEL\" \
    --prompts \"$PROMPTS\" \
    --metrics \"$WARM_METRICS\" \
    --outputs \"$WARM_OUTPUTS\" \
    --max-new-tokens $MAX_NEW_TOKENS \
    --batch-size $BATCH_SIZE \
    --dtype $DTYPE \
    --device-map $DEVICE_MAP"
if [ -n "$REDIS_URL" ]; then
    WARM_CMD="$WARM_CMD --redis-url \"$REDIS_URL\""
fi
eval $WARM_CMD

# Read and compare metrics
echo ""
echo "==== Summary ===="

if [ ! -f "$BASE_METRICS" ] || [ ! -f "$COLD_METRICS" ] || [ ! -f "$WARM_METRICS" ]; then
    echo "ERROR: Missing metrics files"
    exit 1
fi

# Use Python to parse JSON and compute deltas
python3 << EOF
import json
import sys

def percent_delta(from_val, to_val):
    if from_val == 0:
        return 0.0
    return round(((to_val - from_val) / from_val) * 100, 2)

with open("$BASE_METRICS") as f:
    base = json.load(f)
with open("$COLD_METRICS") as f:
    cold = json.load(f)
with open("$WARM_METRICS") as f:
    warm = json.load(f)

base_sum = base["summary"]
cold_sum = cold["summary"]
warm_sum = warm["summary"]

print(f"Model: $MODEL | MaxNewTokens: $MAX_NEW_TOKENS | Batch: $BATCH_SIZE | DType: $DTYPE | Device: $DEVICE_MAP")
print(f"Baseline p50: {base_sum['p50_latency_ms']:.2f} ms, p95: {base_sum['p95_latency_ms']:.2f} ms, TTFB: {base_sum['avg_ttfb_ms']:.2f} ms, TPS: {base_sum['avg_throughput_tps']:.4f}")
print()

print("== Cached (Cold) vs Baseline ==")
lat50 = percent_delta(base_sum['p50_latency_ms'], cold_sum['p50_latency_ms'])
lat95 = percent_delta(base_sum['p95_latency_ms'], cold_sum['p95_latency_ms'])
ttfb = percent_delta(base_sum['avg_ttfb_ms'], cold_sum['avg_ttfb_ms'])
tps = percent_delta(base_sum['avg_throughput_tps'], cold_sum['avg_throughput_tps'])
print(f"p50 latency:  {base_sum['p50_latency_ms']:.2f} ms -> {cold_sum['p50_latency_ms']:.2f} ms  ({lat50}% change)")
print(f"p95 latency:  {base_sum['p95_latency_ms']:.2f} ms -> {cold_sum['p95_latency_ms']:.2f} ms  ({lat95}% change)")
print(f"avg TTFB:     {base_sum['avg_ttfb_ms']:.2f} ms -> {cold_sum['avg_ttfb_ms']:.2f} ms  ({ttfb}% change)")
print(f"avg tokens/s: {base_sum['avg_throughput_tps']:.4f} -> {cold_sum['avg_throughput_tps']:.4f}  ({tps}% change)")
print()

print("== Cached (Warm) vs Baseline ==")
lat50 = percent_delta(base_sum['p50_latency_ms'], warm_sum['p50_latency_ms'])
lat95 = percent_delta(base_sum['p95_latency_ms'], warm_sum['p95_latency_ms'])
ttfb = percent_delta(base_sum['avg_ttfb_ms'], warm_sum['avg_ttfb_ms'])
tps = percent_delta(base_sum['avg_throughput_tps'], warm_sum['avg_throughput_tps'])
print(f"p50 latency:  {base_sum['p50_latency_ms']:.2f} ms -> {warm_sum['p50_latency_ms']:.2f} ms  ({lat50}% change)")
print(f"p95 latency:  {base_sum['p95_latency_ms']:.2f} ms -> {warm_sum['p95_latency_ms']:.2f} ms  ({lat95}% change)")
print(f"avg TTFB:     {base_sum['avg_ttfb_ms']:.2f} ms -> {warm_sum['avg_ttfb_ms']:.2f} ms  ({ttfb}% change)")
print(f"avg tokens/s: {base_sum['avg_throughput_tps']:.4f} -> {warm_sum['avg_throughput_tps']:.4f}  ({tps}% change)")
EOF

