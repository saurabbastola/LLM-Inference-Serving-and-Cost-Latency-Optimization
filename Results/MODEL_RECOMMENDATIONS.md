# Model Recommendations for Multi-Model Benchmarking

## Overview

This guide recommends models to test for comprehensive benchmarking, organized by size and use case. The goal is to demonstrate how quantization benefits scale with model size.

## GPU Memory Considerations

**Hardware used**: laptop NVIDIA RTX 3080 (16 GB; the measured 10.6 GiB peak for FP32 opt-2.7b rules out the 10 GB desktop card)

**Memory Budget** (measured fits, see `analysis/pareto_scaling.py`):
- Baseline (no `--dtype`, loads FP32): ~3.8 bytes per parameter
- Quantized (INT8): ~1.1 bytes per parameter
- Pass `--dtype fp16` to get a real FP16 baseline (~2 bytes per parameter)
- Leave ~1-2GB for system overhead

**Recommended Model Sizes**:
- Small (1-3B): Fits comfortably, baseline + quantized
- Medium (3-7B): May need quantization for baseline
- Large (7B+): Requires quantization, may need model sharding

---

## Recommended Models to Test

### Tier 1: Small Models (1-3B parameters)

**Purpose**: Establish baseline, demonstrate quantization works

#### 1. facebook/opt-1.3b ✅ (Already tested)
- **Size**: 1.3B parameters
- **Memory**: ~2.6GB baseline, ~1.3GB quantized
- **Status**: ✅ Completed
- **Result**: 72.3% memory savings, 2.6x latency overhead

#### 2. facebook/opt-2.7b
- **Size**: 2.7B parameters
- **Memory**: ~5.4GB baseline, ~2.7GB quantized
- **Why**: Natural progression, should show better quantization trade-off
- **Expected**: Similar memory savings, lower latency overhead than 1.3B

#### 3. microsoft/phi-2
- **Size**: 2.7B parameters
- **Memory**: ~5.4GB baseline, ~2.7GB quantized
- **Why**: Efficient architecture, good for comparison
- **Note**: Requires HuggingFace access

#### 4. TinyLlama/TinyLlama-1.1B-Chat-v1.0
- **Size**: 1.1B parameters
- **Memory**: ~2.2GB baseline, ~1.1GB quantized
- **Why**: Very small, fast inference, good for edge cases

---

### Tier 2: Medium Models (3-7B parameters)

**Purpose**: Show quantization benefits increase with size

#### 5. meta-llama/Llama-2-7b-hf
- **Size**: 7B parameters
- **Memory**: ~14GB baseline (won't fit), ~7GB quantized ✅
- **Why**: Industry standard, widely used
- **Note**: Requires HuggingFace access and acceptance of license
- **Expected**: Quantization becomes essential, better latency trade-off

#### 6. mistralai/Mistral-7B-Instruct-v0.2
- **Size**: 7B parameters
- **Memory**: ~14GB baseline (won't fit), ~7GB quantized ✅
- **Why**: Apache 2.0 license (no access restrictions), efficient
- **Expected**: Similar to Llama-2-7B, quantization critical

#### 7. microsoft/phi-1_5
- **Size**: 1.3B parameters (but more efficient)
- **Memory**: ~2.6GB baseline, ~1.3GB quantized
- **Why**: Efficient architecture, good quality for size

---

### Tier 3: Large Models (7B+ parameters)

**Purpose**: Demonstrate quantization is essential for large models

#### 8. meta-llama/Llama-2-13b-hf
- **Size**: 13B parameters
- **Memory**: ~26GB baseline (won't fit), ~13GB quantized (may not fit)
- **Why**: Test limits, may need 4-bit quantization
- **Note**: Likely won't fit even quantized on 10GB GPU

#### 9. meta-llama/Llama-2-70b-hf
- **Size**: 70B parameters
- **Memory**: Too large for single GPU
- **Why**: Not recommended for RTX 3080

---

## Recommended Testing Sequence

### Phase 1: Small Models (Quick validation)
```bash
# Test these first to validate setup
MODELS=(
    "facebook/opt-1.3b:64"      # Already done ✅
    "facebook/opt-2.7b:64"
    "microsoft/phi-2:64"
)
```

### Phase 2: Medium Models (Core testing)
```bash
# These show quantization benefits
MODELS=(
    "mistralai/Mistral-7B-Instruct-v0.2:32"  # Recommended (no license issues)
    "meta-llama/Llama-2-7b-hf:32"            # If you have access
)
```

### Phase 3: Edge Cases (Optional)
```bash
# Test limits and special cases
MODELS=(
    "TinyLlama/TinyLlama-1.1B-Chat-v1.0:64"  # Very small
    # 13B+ models won't fit on 10GB GPU
)
```

---

## Expected Results by Model Size

### Small Models (1-3B)
- **Memory Savings**: 70-75% (consistent)
- **Latency Overhead**: 100-200% (high overhead)
- **Verdict**: Quantization works but overhead significant

### Medium Models (3-7B)
- **Memory Savings**: 70-75% (consistent)
- **Latency Overhead**: 50-100% (moderate overhead)
- **Verdict**: Quantization becomes more beneficial

### Large Models (7B+)
- **Memory Savings**: 70-75% (consistent)
- **Latency Overhead**: 20-50% (low overhead)
- **Verdict**: Quantization essential, minimal performance cost

---

## Running Multi-Model Benchmarks

### Quick Start
```bash
# Make script executable
chmod +x scripts/run_multi_model_bench.sh

# Run with default models
./scripts/run_multi_model_bench.sh

# Or customize models
MODELS=("facebook/opt-2.7b:64" "mistralai/Mistral-7B-Instruct-v0.2:32") \
  ./scripts/run_multi_model_bench.sh
```

### Custom Configuration
```bash
# Edit scripts/run_multi_model_bench.sh and modify the MODELS array
# Then run:
./scripts/run_multi_model_bench.sh
```

### Generate Report
```bash
# After running benchmarks
python3 Results/generate_multi_model_report.py
```

---

## Model Access Requirements

### No Access Required (Open)
- ✅ facebook/opt-* (all sizes)
- ✅ microsoft/phi-*
- ✅ TinyLlama/*
- ✅ mistralai/Mistral-7B-Instruct-v0.2

### Requires HuggingFace Account
- ⚠️ meta-llama/Llama-2-* (accept license)
- ⚠️ microsoft/phi-2 (some versions)

### How to Access
```bash
# Login to HuggingFace
huggingface-cli login

# Or set token
export HF_TOKEN="your_token_here"
```

---

## Troubleshooting

### Out of Memory Errors
- **Solution**: Reduce max_new_tokens or use smaller batch size
- **Example**: Change `:64` to `:32` in model config

### Model Download Fails
- **Solution**: Check HuggingFace access, login if needed
- **Alternative**: Use open models (opt, phi, TinyLlama)

### Quantization Fails
- **Solution**: Ensure bitsandbytes is installed with CUDA support
- **Check**: `python3 -c "import bitsandbytes; print(bitsandbytes.__version__)"`

---

## Success Criteria

After multi-model testing, you should have:

1. ✅ **Baseline established** for 3-5 models across size ranges
2. ✅ **Quantization benefits proven** scale with model size
3. ✅ **Clear data** showing when quantization is beneficial
4. ✅ **Comprehensive report** comparing all models

---

## Next Steps After Multi-Model Testing

1. **Analyze Trends**: How do quantization benefits scale?
2. **Identify Sweet Spots**: Which model sizes benefit most?
3. **Update Documentation**: Add findings to Results/
4. **Plan Mid-Term**: Use data to guide productization

---

*Last Updated: November 2024*

