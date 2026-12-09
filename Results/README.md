# Results

| Path | What it is |
|---|---|
| `comparison_report.txt` | opt-1.3b on RTX 3080: FP16 vs INT8 vs exact-match cache (summary stats) |
| `multi_model_comparison_report.txt` | opt-1.3b, opt-2.7b, phi-2, Mistral-7B on RTX 3080: FP16 vs INT8 (summary stats) |
| `generate_report.py`, `generate_multi_model_report.py` | Rebuild the two text reports from `out/*.json` |
| `MODEL_RECOMMENDATIONS.md` | Which models fit which GPU |

The RTX 3080 runs (Nov 2024) kept only summary statistics (p50, p95, mean TTFB,
mean tokens/s, peak memory). Per-request data and figures from later runs are
written by the scripts in `analysis/` into `Results/raw/` and `Results/figures/`.
