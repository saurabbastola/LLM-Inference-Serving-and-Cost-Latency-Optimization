# Multi-Model Benchmarking Quick Start

## Overview

Test multiple models to demonstrate how quantization benefits scale with model size. This is essential for proving the platform's value across different use cases.

## Quick Start

### Step 1: Review Recommended Models

```bash
cat Results/MODEL_RECOMMENDATIONS.md
```

**Recommended starting models**:
- `facebook/opt-2.7b` - Natural progression from 1.3B
- `mistralai/Mistral-7B-Instruct-v0.2` - 7B model, no license restrictions
- `microsoft/phi-2` - Efficient 2.7B model

### Step 2: Run Multi-Model Benchmarks

```bash
# Make script executable
chmod +x scripts/run_multi_model_bench.sh

# Run with default models (or customize in the script)
./scripts/run_multi_model_bench.sh
```

**What it does**:
- Tests each model with baseline and quantized configurations
- Saves results to `out/` directory with model-specific filenames
- Handles failures gracefully (continues with next model)

### Step 3: Generate Comparison Report

```bash
# Generate comprehensive multi-model report
python3 Results/generate_multi_model_report.py
```

**Output**: `Results/multi_model_comparison_report.txt`

## Customizing Models to Test

### Option 1: Edit the Script

Edit `scripts/run_multi_model_bench.sh` and modify the `MODELS` array:

```bash
MODELS=(
    "facebook/opt-2.7b:64"
    "mistralai/Mistral-7B-Instruct-v0.2:32"
    "microsoft/phi-2:64"
)
```

Format: `"model_name:max_tokens"`

### Option 2: Environment Variables

```bash
# Set custom models (requires script modification to support this)
export BENCHMARK_MODELS="opt-2.7b,mistral-7b"
./scripts/run_multi_model_bench.sh
```

## Expected Results

### Small Models (1-3B)
- Memory savings: ~70-75%
- Latency overhead: 100-200% (high)
- **Verdict**: Quantization works but overhead significant

### Medium Models (3-7B)
- Memory savings: ~70-75%
- Latency overhead: 50-100% (moderate)
- **Verdict**: Quantization becomes more beneficial

### Large Models (7B+)
- Memory savings: ~70-75%
- Latency overhead: 20-50% (low)
- **Verdict**: Quantization essential, minimal performance cost

## Troubleshooting

### Out of Memory
```bash
# Reduce max tokens for larger models
# In script, change :64 to :32 or :16
```

### Model Download Fails
```bash
# Login to HuggingFace if needed
huggingface-cli login

# Or use open models (opt, phi, TinyLlama)
```

### Script Fails on One Model
- Script continues with next model
- Check `out/` directory for successful results
- Review error messages in terminal

## Output Files

After running, you'll have:

```
out/
├── facebook_opt-1.3b_baseline.json
├── facebook_opt-1.3b_quantized.json
├── facebook_opt-2.7b_baseline.json
├── facebook_opt-2.7b_quantized.json
├── mistralai_Mistral-7B-Instruct-v0.2_baseline.json
└── mistralai_Mistral-7B-Instruct-v0.2_quantized.json
```

## Next Steps

1. **Review Results**: Check `Results/multi_model_comparison_report.txt`
2. **Analyze Trends**: How do benefits scale with model size?
3. **Update Documentation**: Add findings to `Results/findings_summary.md`
4. **Plan Productization**: Use data to guide mid-term phase

---

*For detailed model recommendations, see `Results/MODEL_RECOMMENDATIONS.md`*

