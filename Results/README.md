# Benchmark Results

This folder contains all benchmark results from the immediate execution plan.

## Structure

```
Results/
├── README.md                    # This file
├── comparison_report.txt         # Comprehensive comparison of all benchmarks
├── findings_summary.md          # Key findings and insights
├── execution_summary.md         # What was accomplished
├── raw_results/                 # Original JSON output files
│   ├── baseline.json
│   ├── quantized.json
│   ├── cached_cold.json
│   └── cached_warm.json
└── generate_report.py           # Script to regenerate comparison report
```

## Hardware Configuration

- **GPU**: NVIDIA GeForce RTX 3080
- **OS**: Linux (Razer X Lambda laptop)
- **Model**: facebook/opt-1.3b
- **Test Date**: November 2024

## Quick Summary

### Single Model (opt-1.3b) Results

| Configuration | p50 Latency | Throughput | GPU Memory |
|--------------|-------------|------------|------------|
| Baseline (GPU) | 1.08s | 57.3 tokens/s | 5.6 GB |
| Quantized (8-bit) | 2.80s | 22.8 tokens/s | 1.5 GB |
| Cached (Cold) | 1.08s | 58.7 tokens/s | 5.6 GB |
| Cached (Warm) | 1.08s | 58.6 tokens/s | 5.6 GB |

**Key Finding**: Quantization achieves 72.3% memory reduction but adds 2.6x latency overhead for small models.

**Important**: See `BENCHMARK_METHODOLOGY.md` for detailed explanation of reference points and what we compared against.

### Multi-Model Results (1.3B to 7B)

**Key Breakthrough**: The 7B model (Mistral) shows quantization is **essential** for large models:
- Baseline: 86.7s (unusable, offloading to CPU)
- Quantized: 2.8s (**30x faster**, fits in GPU)
- **Conclusion**: Quantization makes 7B models usable on 10GB GPUs

See `multi_model_findings.md` for detailed analysis.

## Files

### Reports
- `comparison_report.txt` - Detailed numerical comparison (single model: opt-1.3b)
- `multi_model_comparison_report.txt` - Cross-model comparison (4 models: 1.3B to 7B)
- `findings_summary.md` - Business and technical insights (single model)
- `multi_model_findings.md` - **Key findings from multi-model testing** ⭐
- `execution_summary.md` - What was accomplished in this phase

### Guides
- `MODEL_RECOMMENDATIONS.md` - Guide for testing multiple models

### Scripts
- `generate_report.py` - Script to regenerate single-model report
- `generate_multi_model_report.py` - Script to generate multi-model report

## Multi-Model Testing

To test multiple models and see how quantization benefits scale:

```bash
# Run benchmarks across multiple models
chmod +x scripts/run_multi_model_bench.sh
./scripts/run_multi_model_bench.sh

# Generate multi-model comparison report
python3 Results/generate_multi_model_report.py
```

See `MODEL_RECOMMENDATIONS.md` for recommended models to test.

