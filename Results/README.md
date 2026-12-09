# Results

| Path | What it is | Made by |
|---|---|---|
| `raw/load_<regime>_c<N>.json` | per-request latency, queue time, cache hit, 200 requests per file (M5 Pro CPU, opt-350m) | `scripts/run_load_study.sh` |
| `raw/latency_summary.csv` | quantiles, IQR, tail amplification, p99 bootstrap CI, lognormal check | `analysis/latency_distributions.py` |
| `raw/quantization_tradeoff.csv`, `raw/quantization_outputs.json` | FP32 vs INT8 memory, speed, perplexity, output agreement; the paired outputs | `analysis/quantization_tradeoff.py` |
| `raw/cache_threshold_sweep.csv`, `raw/cache_summary.json` | hit rate / false-hit rate / recall per threshold, ROC AUC, operating point | `analysis/cache_sensitivity.py` |
| `raw/pareto_points.csv`, `raw/scaling_fits.json` | cost per 1M tokens, estimated p99, memory fits, per-model SLA picks | `analysis/pareto_scaling.py` |
| `figures/*.png` | all figures in the top-level README | the scripts above |
| `multi_model_comparison_report.txt` | opt-1.3b, opt-2.7b, phi-2, Mistral-7B on a laptop RTX 3080: FP32 vs INT8 (summary stats only) | `generate_multi_model_report.py` |
| `comparison_report.txt` | opt-1.3b on RTX 3080: FP32 vs INT8 vs exact-match cache | `generate_report.py` |
| `MODEL_RECOMMENDATIONS.md` | which models fit which GPU | |

The RTX 3080 runs (Nov 2024) kept only summary statistics. Their raw JSON is
not in the repo, so the two text reports are the source for
`analysis/pareto_scaling.py`.
