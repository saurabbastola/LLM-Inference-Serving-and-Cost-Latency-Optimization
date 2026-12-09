# LLM Inference Serving: Cost and Latency Benchmarks

Benchmarks for serving open LLMs with HuggingFace Transformers, comparing an
FP16 baseline against 8-bit quantization and request caching.

## Layout

```text
benchmarks/   baseline / quantized / cached benchmark runners (HF Transformers)
engine/       vLLM-backed FastAPI server, exact-match cache, metrics
serving/      minimal FastAPI server
dashboard/    cost-per-token calculator used by the server
kubernetes/   Deployment, Service and HPA manifests
grafana/      Prometheus config and dashboards
Results/      benchmark reports and the scripts that build them
data/         prompt set
docs/         setup guides (Linux, Docker, multi-model runs)
```

## Running a benchmark

Run from the repo root (the scripts import `benchmarks.*`, so use `-m`):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # add requirements-gpu.txt on NVIDIA

python -m benchmarks.run_baseline  --model facebook/opt-1.3b --prompts data/prompts.jsonl --metrics out/baseline.json
python -m benchmarks.run_quantized --model facebook/opt-1.3b --prompts data/prompts.jsonl --metrics out/quantized.json --bnb-int8
python -m benchmarks.run_cached    --model facebook/opt-1.3b --prompts data/prompts.jsonl --metrics out/cached.json

python Results/generate_report.py
```

## Results so far (RTX 3080, 10 GB)

| Model | FP16 p50 | INT8 p50 | FP16 memory | INT8 memory |
|---|---|---|---|---|
| opt-1.3b | 1.08 s | 2.84 s | 5.6 GB | 1.6 GB |
| opt-2.7b | 2.07 s | 3.63 s | 10.9 GB | 2.9 GB |
| phi-2 | 2.17 s | 3.09 s | 10.7 GB | 3.0 GB |
| Mistral-7B | 86.7 s* | 2.83 s | 13.5 GB | 7.5 GB |

\* FP16 Mistral-7B does not fit in 10 GB and was partly offloaded to CPU.

INT8 cuts weight memory by about 72% for models that fit, at a 40–160%
latency cost. For a model that doesn't fit in FP16, INT8 is what keeps it on
the GPU. Full reports are in `Results/`.
