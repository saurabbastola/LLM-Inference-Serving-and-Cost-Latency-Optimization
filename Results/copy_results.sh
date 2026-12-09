#!/bin/bash
# Copy benchmark results to Results/raw_results folder

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
RESULTS_DIR="$SCRIPT_DIR"
RAW_RESULTS_DIR="$RESULTS_DIR/raw_results"

echo "Copying benchmark results to Results/raw_results/..."

# Create raw_results directory
mkdir -p "$RAW_RESULTS_DIR"

# Copy result files
if [ -f "$PROJECT_ROOT/out/baseline.json" ]; then
    cp "$PROJECT_ROOT/out/baseline.json" "$RAW_RESULTS_DIR/"
    echo "✅ Copied baseline.json"
else
    echo "⚠️  baseline.json not found"
fi

if [ -f "$PROJECT_ROOT/out/quantized.json" ]; then
    cp "$PROJECT_ROOT/out/quantized.json" "$RAW_RESULTS_DIR/"
    echo "✅ Copied quantized.json"
else
    echo "⚠️  quantized.json not found"
fi

if [ -f "$PROJECT_ROOT/out/cached_cold.json" ]; then
    cp "$PROJECT_ROOT/out/cached_cold.json" "$RAW_RESULTS_DIR/"
    echo "✅ Copied cached_cold.json"
else
    echo "⚠️  cached_cold.json not found"
fi

if [ -f "$PROJECT_ROOT/out/cached_warm.json" ]; then
    cp "$PROJECT_ROOT/out/cached_warm.json" "$RAW_RESULTS_DIR/"
    echo "✅ Copied cached_warm.json"
else
    echo "⚠️  cached_warm.json not found"
fi

echo ""
echo "✅ Results copied to $RAW_RESULTS_DIR"

