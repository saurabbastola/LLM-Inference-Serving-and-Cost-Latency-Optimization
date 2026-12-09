#!/bin/bash
# Run benchmarks across multiple models
# This script tests baseline and quantized configurations for each model

set -e

# Configuration
PROMPTS="${PROMPTS:-data/prompts.jsonl}"
OUT_DIR="${OUT_DIR:-out}"
MAX_NEW_TOKENS="${MAX_NEW_TOKENS:-64}"
BATCH_SIZE="${BATCH_SIZE:-1}"
DTYPE="${DTYPE:-auto}"
DEVICE_MAP="${DEVICE_MAP:-auto}"

# Models to test (adjust based on GPU memory)
# Format: "model_name:max_tokens" where max_tokens is adjusted for model size
MODELS=(
    "facebook/opt-1.3b:64"
    "facebook/opt-2.7b:64"
    "meta-llama/Llama-2-7b-hf:32"  # Requires HuggingFace access
    "mistralai/Mistral-7B-Instruct-v0.2:32"  # Alternative to Llama
    "microsoft/phi-2:64"  # Small but efficient
)

# Alternative smaller models if GPU memory is limited
SMALL_MODELS=(
    "facebook/opt-1.3b:64"
    "facebook/opt-2.7b:64"
    "microsoft/phi-2:64"
    "TinyLlama/TinyLlama-1.1B-Chat-v1.0:64"
)

echo "==== Multi-Model Benchmark Runner ===="
echo "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo 'Unknown')"
echo "Prompts: $PROMPTS"
echo "Output Directory: $OUT_DIR"
echo ""

# Check GPU memory
if command -v nvidia-smi &> /dev/null; then
    GPU_MEM=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -1)
    echo "GPU Memory: ${GPU_MEM}MB"
    echo ""
    
    # Adjust model list based on GPU memory
    if [ "$GPU_MEM" -lt 12000 ]; then
        echo "⚠️  Limited GPU memory detected. Using smaller model set."
        MODELS=("${SMALL_MODELS[@]}")
    fi
fi

mkdir -p "$OUT_DIR"

# Function to run benchmarks for a model
run_model_benchmarks() {
    local model=$1
    local max_tokens=$2
    local model_safe=$(echo "$model" | tr '/' '_' | tr ':' '_')
    
    echo ""
    echo "=========================================="
    echo "Testing: $model"
    echo "Max Tokens: $max_tokens"
    echo "=========================================="
    echo ""
    
    # Baseline
    echo "==> Running baseline for $model..."
    python3 -m benchmarks.run_baseline \
        --model "$model" \
        --prompts "$PROMPTS" \
        --metrics "$OUT_DIR/${model_safe}_baseline.json" \
        --outputs "$OUT_DIR/${model_safe}_baseline_outputs.json" \
        --max-new-tokens "$max_tokens" \
        --batch-size "$BATCH_SIZE" \
        --dtype "$DTYPE" \
        --device-map "$DEVICE_MAP" || {
        echo "⚠️  Baseline failed for $model, skipping..."
        return 1
    }
    
    # Quantized (8-bit)
    echo ""
    echo "==> Running quantized (8-bit) for $model..."
    python3 -m benchmarks.run_quantized \
        --model "$model" \
        --prompts "$PROMPTS" \
        --metrics "$OUT_DIR/${model_safe}_quantized.json" \
        --outputs "$OUT_DIR/${model_safe}_quantized_outputs.json" \
        --bnb-int8 \
        --max-new-tokens "$max_tokens" \
        --batch-size "$BATCH_SIZE" \
        --dtype "$DTYPE" \
        --device-map "$DEVICE_MAP" || {
        echo "⚠️  Quantized failed for $model, continuing..."
    }
    
    echo ""
    echo "✅ Completed benchmarks for $model"
}

# Run benchmarks for each model
SUCCESSFUL_MODELS=()
FAILED_MODELS=()

for model_config in "${MODELS[@]}"; do
    IFS=':' read -r model max_tokens <<< "$model_config"
    
    if run_model_benchmarks "$model" "$max_tokens"; then
        SUCCESSFUL_MODELS+=("$model")
    else
        FAILED_MODELS+=("$model")
    fi
    
    # Small delay between models
    sleep 2
done

# Summary
echo ""
echo "=========================================="
echo "BENCHMARK SUMMARY"
echo "=========================================="
echo ""
echo "✅ Successful: ${#SUCCESSFUL_MODELS[@]} models"
for model in "${SUCCESSFUL_MODELS[@]}"; do
    echo "   - $model"
done

if [ ${#FAILED_MODELS[@]} -gt 0 ]; then
    echo ""
    echo "❌ Failed: ${#FAILED_MODELS[@]} models"
    for model in "${FAILED_MODELS[@]}"; do
        echo "   - $model"
    done
fi

echo ""
echo "Results saved in: $OUT_DIR"
echo ""
echo "To generate comparison report:"
echo "  python3 Results/generate_multi_model_report.py"

