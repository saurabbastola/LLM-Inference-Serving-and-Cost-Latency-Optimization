# LLM Inference Serving: Latency, Memory, Quality and Cost Trade-offs

An empirical study of three common serving optimizations for open LLMs (weight
quantization, semantic response caching, and model-size selection), measured
on real hardware with per-request latency data, quality checks against the
unoptimized model, and the scripts to reproduce every number and figure.

## Key results (RTX 3080 benchmark)

- ✅ **72.3% GPU memory reduction** with 8-bit quantization (opt-1.3b: 5.6 → 1.6 GB), consistent at 72–73% for every model that fits on the GPU
- ✅ **7B made usable:** INT8 takes Mistral-7B from 13.5 GB (did not fit, CPU offload) to 7.5 GB, which fits a 10 GB GPU, and runs **30× faster** (86.7 s → 2.8 s per prompt)
- ✅ **Baseline established:** 1.08 s latency and 57.3 tokens/s for opt-1.3b on an RTX 3080
- ✅ **Multi-model validation:** 4 models from 1.3B to 7B. The INT8 latency penalty shrinks as models grow (+163% at opt-1.3b, +42% at phi-2) and becomes a 30× gain at 7B
- ✅ **Benchmark infrastructure:** baseline / quantized / cached runners, FastAPI server with semantic cache, async load tester, Docker + Kubernetes, automation scripts for Linux (bash) and Windows (PowerShell)

**Key finding:** quantization is essential for 7B+ models on memory-constrained
GPUs. It turns a model that only runs with CPU offload into one that fits and
runs on a 10 GB-class GPU, instead of needing a 40 GB+ card. For models that
already fit, it trades latency for memory.

**Reference point:** the benchmarks compare standard HuggingFace Transformers
at its default dtype (FP32) with bitsandbytes INT8. The 30× improvement for the
7B model compares CPU offload (baseline, model didn't fit) with GPU execution
(quantized, model fits). Full tables are under
[Earlier GPU runs](#earlier-gpu-runs-four-models-on-a-laptop-rtx-3080-nov-2024).

## Abstract

Serving an LLM means picking a point in a space of conflicting objectives. We
look at four of them: tail latency $L_{p99}$, peak memory $M_{\text{peak}}$,
semantic fidelity to the unoptimized model $F$, and cost per generated token
$C$. For a configuration $x$ (model size, precision, cache threshold), we want
the configurations that are not dominated on

$$
\min_{x}\;\big(L_{p99}(x),\; M_{\text{peak}}(x),\; C(x),\; -F(x)\big)
\quad \text{s.t.}\quad L_{p99}(x) \le L_{\text{SLA}},\;\; M_{\text{peak}}(x) \le M_{\text{GPU}}.
$$

We measure four experiments: (E1) per-request latency of FP32, INT8 and
semantic-cache serving under 1, 4 and 8 concurrent clients; (E2) INT8 memory,
speed and output fidelity from 125M to 1.3B parameters; (E3) the semantic cache
threshold's trade-off between hit rate and wrong answers on 2,000 labelled Quora
question pairs; and (E4) cost per token vs tail latency for 1.3B–7B models on a
GPU. Main findings:

1. **Without batching, load moves the whole latency distribution.** p50 goes
   from 0.43 s to 1.71 s to 3.22 s at 1, 4 and 8 clients, while throughput
   stays at about 2.5 req/s. Almost all of the added time is queueing (2.7 s of
   the 3.1 s mean at 8 clients). The p99/p50 ratio actually shrinks (1.21 → 1.10).
2. **INT8 cuts weight memory by 43–73%; whether it speeds things up depends
   on the hardware.** On CPU, dynamic INT8 is 1.0× at 125M, 1.09× at 350M and
   1.70× at 1.3B. With bitsandbytes on GPU it is 1.4–2.6× *slower* for every
   model that fits in FP32, and 30× faster for the one that doesn't (Mistral-7B).
3. **Perplexity understates how much quantization changes outputs.** WikiText-2
   perplexity rises only 1.7–5.1%, yet greedy INT8 outputs match FP32 exactly
   only 5–7.5% of the time (ROUGE-L 0.36–0.52).
4. **Semantic caching has a hard accuracy ceiling on real paraphrase data.** With
   bge-base embeddings (ROC AUC 0.86), keeping wrong answers at or below 10% of
   hits needs t ≥ 0.96, and at that threshold the cache catches only 18% of
   true duplicates. A hit costs 13 ms against about 430 ms for generation, but
   with hit rates below 50% the cache improves mean latency and throughput, not
   p50 or p99.

📄 **Poster:** [`report.pdf`](report.pdf), a one-page summary of the study (48×36 in), built from the result files by `analysis/make_poster.py`.

## Results at a glance

| Question | Answer | Evidence |
|---|---|---|
| Q1. How does load shape latency on a plain Transformers server? | It shifts the whole distribution: p50 0.43 → 1.71 → 3.22 s at 1/4/8 clients. Throughput stays at ~2.5 req/s; the added time is queueing | E1, 1,800 requests |
| Q2a. Does INT8 make inference faster? | On CPU yes, more for bigger models (1.01× → 1.70×). On GPU with bitsandbytes no: 1.4–2.6× slower unless it is what lets the model fit (Mistral-7B: 30× faster) | E1, E2, earlier GPU runs |
| Q2b. What does INT8 cost in quality? | Little by perplexity (+1.7% to +5.1%), a lot by output agreement (5–7.5% exact match with FP32) | E2, 3 models × 40 prompts |
| Q3. How safe is a semantic cache? | To keep wrong answers ≤ 10% of hits you need t ≥ 0.96, which catches 18% of duplicates | E3, 2,000 labelled pairs |
| Q4. Which precision is cheapest under a p99 SLA? | FP32 for every model that fits in GPU memory; INT8 only for the model that doesn't | E4 |

![Poster preview](Results/figures/poster_preview.png)

## System architecture

```mermaid
flowchart LR
    C[Clients<br/>benchmarks/load_test.py] -->|POST /generate| API[FastAPI<br/>serving/app.py]
    API --> SC{Semantic cache<br/>bge-base embedding,<br/>cosine ≥ t?}
    SC -->|hit| R[Cached answer]
    SC -->|miss| Q[Request queue<br/>one model instance, no batching]
    Q --> E[Inference engine<br/>HF Transformers<br/>FP32 or INT8 dynamic]
    E -->|store embedding + answer| SC
    E --> R
    subgraph K8s[Kubernetes, kubernetes/]
        HPA[HPA on CPU / memory] -.scales.-> API
    end
```

| Component | Code | Notes |
|---|---|---|
| Serving layer | `serving/app.py` | FastAPI, CPU. `MODEL_NAME`, `QUANTIZE=none\|int8`, `SEMANTIC_CACHE_THRESHOLD` |
| Semantic cache | `engine/caching/semantic_cache.py` | Normalized embeddings, brute-force cosine, lookup before the queue |
| Quantized engine | `benchmarks/run_utils.py::load_cpu_model` | `torch.ao` dynamic INT8 on every `nn.Linear` (CPU); bitsandbytes INT8 on CUDA |
| GPU server (not used in the measurements) | `engine/serving/api.py` | vLLM backend, exact-match cache, Prometheus `/metrics` for the Grafana dashboards |
| Autoscaling | `kubernetes/` | Deployment, Service, HPA (CPU 70% / memory 80%, 1–10 replicas). Not part of the measured runs |

The server keeps a single model instance behind a lock and does not batch, so
concurrent requests queue. This is deliberate: it is how a plain Transformers
deployment behaves, and it makes the queueing contribution to tail latency
easy to see. Cache lookups happen before the queue, so hits skip it.

## Methodology

### Experiments

| | E1 Tail latency | E2 Quantization quality | E3 Cache threshold | E4 Cost & scaling |
|---|---|---|---|---|
| Hardware | Apple M5 Pro, 24 GB, CPU | Apple M5 Pro, 24 GB, CPU | Apple M5 Pro, CPU | Laptop RTX 3080 16 GB¹ |
| Models | opt-350m | opt-125m, opt-350m, opt-1.3b | bge-base-en-v1.5 (embedder) | opt-1.3b, opt-2.7b, phi-2, Mistral-7B-Instruct-v0.2 |
| Precision | FP32, INT8 dynamic | FP32, INT8 dynamic | – | default dtype (FP32²), INT8 bitsandbytes |
| Workload | 200 requests from QQP: 100 seed questions, 50 paraphrases of seeds, 50 new | 40 QQP questions; WikiText-2 test | 2,000 QQP validation pairs, 50% duplicates | 5 prompts, batch 1 |
| Generation | greedy, 32 new tokens | greedy, 48 new tokens | – | sampling (T=0.7, top-p 0.95), 64 new tokens (32 for 7B) |
| Load | closed loop, 1 / 4 / 8 concurrent clients | sequential | – | sequential |
| Script | `scripts/run_load_study.sh`, `analysis/latency_distributions.py` | `analysis/quantization_tradeoff.py` | `analysis/cache_sensitivity.py` | `analysis/pareto_scaling.py` |

Software: Python 3.11, PyTorch 2.15, transformers 5.27, sentence-transformers.
Seeds are fixed for data sampling and bootstrap resampling.

¹ The original notes say "RTX 3080, 10 GB", but FP32 opt-2.7b peaked at 10.6 GiB,
which a 10 GB card cannot hold. The runs were on a Razer/Lambda laptop, whose
RTX 3080 has 16 GB.
² `run_baseline.py` was run without `--dtype`, and transformers 4.x then loads
FP32. The measured 3.8 bytes per parameter confirms it. Earlier write-ups
called this baseline FP16; they were wrong.

### Metrics

- **Latency**: end-to-end at the client. Quantiles p50/p90/p95/p99/p99.9,
  IQR, tail amplification $p_{99}/p_{50}$, and a 2,000-sample bootstrap 95% CI on p99.
  With n = 200, p99.9 is effectively the maximum and is reported for completeness only.
- **Memory**: E2 uses the serialized `state_dict` size (counts packed INT8
  weights correctly); E4 uses `torch.cuda.max_memory_allocated`.
- **Fidelity**: WikiText-2 perplexity (24 non-overlapping 512-token windows);
  agreement of INT8 greedy outputs with FP32 greedy outputs on the same
  prompts: ROUGE-L F1, cosine similarity of output embeddings, exact match.
- **Cache**: hit rate $P(s \ge t)$, false-hit rate $P(y=0 \mid s \ge t)$
  (hits that return another question's answer), duplicate recall
  $P(s \ge t \mid y=1)$, ROC AUC.
- **Cost** per 1M generated tokens:

  $$C = \frac{\text{GPU price (USD/h)}}{\text{tokens/s} \times 3600} \times 10^6$$

  single stream, using the USD 0.50/h RTX 3080 rate from
  `dashboard/cost_calculator.py`. Batching would lower all of these.
- **p99 for E4**: those runs only kept p50 and p95, so p99 is extrapolated by
  fitting a lognormal to the two quantiles:
  $\sigma = \ln(p_{95}/p_{50})/z_{0.95}$, $\hat p_{99} = p_{50}\,e^{z_{0.99}\sigma}$.
  E1 checks this estimator against measured p99.

## Results

### E1: Tail latency under load (opt-350m, CPU, 200 requests per cell)

![Latency ECDF](Results/figures/latency_ecdf.png)
![Latency violins](Results/figures/latency_violin.png)

| Regime | Clients | p50 | p90 | p95 | p99 [95% CI] | p99.9 | IQR | p99/p50 | Mean | Req/s |
|---|---|---|---|---|---|---|---|---|---|---|
| FP32 baseline | 1 | 431 | 461 | 470 | 520 [478, 628] | 626 | 13 | 1.21 | 412 | 2.43 |
| INT8 dynamic | 1 | 373 | 393 | 406 | 431 [407, 483] | 473 | 9 | 1.16 | 365 | 2.74 |
| Semantic cache (t = 0.90) | 1 | 442 | 468 | 496 | 557 [504, 580] | 576 | 32 | 1.26 | 372 | 2.69 |
| FP32 baseline | 4 | 1707 | 1749 | 1767 | 1842 [1774, 1869] | 1866 | 226 | 1.08 | 1616 | 2.46 |
| INT8 dynamic | 4 | 1509 | 1576 | 1588 | 1627 [1600, 1629] | 1629 | 104 | 1.08 | 1472 | 2.70 |
| Semantic cache (t = 0.90) | 4 | 1600 | 1742 | 1756 | 1797 [1769, 1816] | 1813 | 299 | 1.12 | 1400 | 2.83 |
| FP32 baseline | 8 | 3223 | 3434 | 3477 | 3533 [3490, 3559] | 3559 | 402 | 1.10 | 3147 | 2.50 |
| INT8 dynamic | 8 | 2937 | 3039 | 3054 | 3070 [3057, 3082] | 3082 | 183 | 1.05 | 2856 | 2.76 |
| Semantic cache (t = 0.90) | 8 | 3228 | 3484 | 3503 | 3542 [3519, 3547] | 3546 | 469 | 1.10 | 2784 | 2.81 |

All latencies in ms, measured at the client. Raw data: `Results/raw/load_*.json`, summary: `Results/raw/latency_summary.csv`.

- **Latency grows linearly with clients because throughput is fixed.** A
  single unbatched model instance serves about 2.5 req/s whatever the load, so
  by Little's law the latency scales with the number of clients. At 8 clients,
  2.7 s of the 3.1 s mean is time spent waiting for the model lock. Adding
  clients does not add capacity; batching or more replicas (the HPA) would.
- **Tail amplification is low and shrinks with load.** p99/p50 falls from
  1.21 to 1.10. The workload has fixed-length outputs, so service time barely
  varies, and queueing adds a nearly constant delay that pushes the median up
  more than it spreads the tail. Workloads with variable output lengths will
  have heavier tails than these.
- **INT8 helps at every load level**: 9–14% lower p50 and 10–13% more
  throughput for opt-350m on this CPU, with a 30–55% smaller IQR.
- **The cache makes the distribution bimodal.** 25 of 50 paraphrased
  duplicates hit (median 13 ms); 0 of 50 unrelated questions false-hit. With a
  12.5% overall hit rate, p50 and p99 are still cache misses. Misses pay an
  extra ~12 ms for the embedding lookup, so at 1 client p50 is slightly *worse*
  than the baseline. The benefit is in the mean (−10% to −13%) and in
  throughput (+11% to +15%), since hits free up model time.
- **Statistical tests vs FP32 at the same load** (`Results/raw/latency_tests.csv`):

  | Regime | Clients | Δ p50 [95% CI] | Δ mean [95% CI] | Cliff's δ | Mann–Whitney p |
  |---|---|---|---|---|---|
  | INT8 | 1 | −59 ms [−60, −57] | −47 ms [−59, −33] | −0.72 | 9e-36 |
  | INT8 | 4 | −198 ms [−211, −151] | −144 ms [−176, −112] | −0.57 | 4e-23 |
  | INT8 | 8 | −287 ms [−335, −243] | −291 ms [−364, −221] | −0.65 | 2e-29 |
  | Semantic cache | 1 | +10 ms [+8, +12] | −40 ms [−63, −16] | +0.24 | 2e-5 |
  | Semantic cache | 4 | −106 ms [−139, −1] | −216 ms [−300, −138] | −0.20 | 7e-4 |
  | Semantic cache | 8 | +4 ms [−57, +40] | −363 ms [−537, −208] | −0.03 | 0.57 |

  INT8's speedup is significant with a large effect at every load. The cache
  always lowers the mean (its CI excludes 0), but its median effect is small,
  even slightly negative at 1 client, and not significant at 8 clients. This
  is the "mean, not median" pattern above stated formally. Caveat: requests
  in a closed-loop run are not independent (they share the queue), so the
  p-values are optimistic. The bootstrap CIs and effect sizes are the more
  reliable read.
- **The lognormal estimate of p99 from p50 and p95 lands within −7% to +2% of
  the measured p99** across all nine cells. That is the justification for
  using it on the RTX 3080 data in E4.

### E2: INT8 memory, speed and fidelity by model size (CPU)

![Quantization trade-off](Results/figures/quantization_tradeoff.png)

| Model | Weights FP32 → INT8 | Tokens/s FP32 → INT8 | Speedup | Perplexity FP32 → INT8 | ROUGE-L vs FP32 (p10) | Embedding cos (p10) | Exact match |
|---|---|---|---|---|---|---|---|
| opt-125m | 501 → 285 MB (−43%) | 177 → 178 | 1.01× | 41.9 → 44.1 (+5.1%) | 0.52 (0.22) | 0.81 (0.62) | 7.5% |
| opt-350m | 1325 → 442 MB (−67%) | 72 → 78 | 1.09× | 33.4 → 33.9 (+1.7%) | 0.46 (0.12) | 0.80 (0.60) | 7.5% |
| opt-1.3b | 5263 → 1743 MB (−67%) | 21 → 36 | 1.70× | 21.7 → 22.6 (+4.3%) | 0.36 (0.14) | 0.77 (0.53) | 5.0% |

- **Memory**: dynamic INT8 quantizes only `nn.Linear` weights. Embeddings
  stay FP32, which is why opt-125m (large embedding share) saves only 43%.
- **Speed**: the INT8 gain grows with model size because decoding is
  memory-bandwidth bound: the bigger the weights, the more there is to gain
  from moving a quarter of the bytes. Compare E4, where bitsandbytes INT8 on GPU is
  *slower*: it de-quantizes outlier features on the fly, which costs more than
  it saves when the model already fits in memory.
- **Fidelity**: by perplexity, INT8 is nearly free (+1.7% to +5.1%). By
  output agreement, it is not: greedy decoding flips at the first token where
  the top two logits are close, and from then on the texts diverge. Only 5–7.5%
  of outputs are identical and the 10th-percentile ROUGE-L is 0.12–0.22. If a
  deployment depends on reproducing FP32 outputs (regression tests, cached
  evals), perplexity is the wrong acceptance metric. Paired outputs are in
  `Results/raw/quantization_outputs.json`.

### E3: Semantic cache threshold sensitivity (2,000 QQP validation pairs)

![Cache threshold sweep](Results/figures/cache_threshold_sensitivity.png)
![Similarity histogram](Results/figures/cache_similarity_hist.png)

| Threshold t | Hit rate | False-hit rate (wrong answers among hits) | Duplicate recall | FPR |
|---|---|---|---|---|
| 0.80 | 62.3% | 28.1% | 89.6% | 35.0% |
| 0.85 | 47.7% | 22.4% | 74.0% | 21.4% |
| 0.90 | 30.2% | 15.2% | 51.3% | 9.2% |
| 0.93 | 19.5% | 13.1% | 33.9% | 5.1% |
| 0.95 | 12.8% | 10.5% | 23.0% | 2.7% |
| **0.96** | **10.0%** | **9.5%** [5.6, 13.7] | **18.2%** [15.7, 20.6] | 1.9% |
| 0.97 | 7.6% | 7.9% | 13.9% | 1.2% |

Hit rate depends on the 50/50 duplicate mix. False-hit rate, recall and FPR do not.
Brackets are bootstrap 95% CIs. One lookup (embedding a query) costs 11.5 ms on CPU.

- **There is no clean knee.** Non-duplicate QQP pairs are usually about the same
  topic (mean similarity 0.71 vs 0.89 for duplicates), so the two
  distributions overlap heavily above 0.8. Every threshold that catches most
  duplicates also serves a wrong answer for one hit in five or more.
- **Operating point.** The highest hit rate with false hits ≤ 10% is t = 0.96:
  one duplicate in five is caught, and 1 in 10 hits is still wrong. The common default
  of 0.90 catches half the duplicates but 15% of its hits are wrong answers.
- In E1 the workload's "new" questions were unrelated to the seeds, so they
  never false-hit at t = 0.90. QQP's hard negatives are the realistic case.
  Picking the threshold from an easy workload would underestimate the error.

### Earlier GPU runs: four models on a laptop RTX 3080 (Nov 2024)

These are the original measurements, copied unchanged from
`Results/multi_model_comparison_report.txt` and `Results/comparison_report.txt`.
They were not re-run for this study. Setup: HF Transformers, batch 1, 5 prompts
(`data/prompts.jsonl`), sampling (T = 0.7, top-p 0.95), 64 new tokens (32 for
Mistral-7B). Baseline = default dtype, which is FP32 (see the notes under Methodology); INT8 =
bitsandbytes. E4 below derives cost and p99 from these numbers.

**FP32 vs INT8 across model sizes**

| Model | Params | Precision | p50 latency | p95 latency | Avg TTFB¹ | Tokens/s | Peak GPU memory |
|---|---|---|---|---|---|---|---|
| facebook/opt-1.3b | 1.3B | FP32 | 1,078 ms | 1,185 ms | 1,057 ms | 58.84 | 5,608 MB |
| | | INT8 | 2,837 ms | 2,961 ms | 2,097 ms | 22.41 | 1,556 MB |
| facebook/opt-2.7b | 2.7B | FP32 | 2,074 ms | 2,192 ms | 1,587 ms | 30.65 | 10,852 MB |
| | | INT8 | 3,627 ms | 3,865 ms | 3,190 ms | 17.25 | 2,911 MB |
| microsoft/phi-2 | 2.7B | FP32 | 2,174 ms | 2,290 ms | 2,108 ms | 28.95 | 10,665 MB |
| | | INT8 | 3,090 ms | 3,238 ms | 3,042 ms | 20.39 | 2,986 MB |
| mistralai/Mistral-7B-Instruct-v0.2 | 7.2B | FP32² | 86,696 ms | 87,124 ms | 86,772 ms | 0.39 | 13,502 MB |
| | | INT8 | 2,830 ms | 3,014 ms | 2,850 ms | 11.88 | 7,528 MB |

**Effect of INT8 relative to FP32**

| Model | Memory | p50 latency | Throughput |
|---|---|---|---|
| opt-1.3b | −72.3% | +163.2% | −61.9% |
| opt-2.7b | −73.2% | +74.9% | −43.7% |
| phi-2 | −72.0% | +42.1% | −29.6% |
| Mistral-7B | −44.2% | −96.7% | +2,931.9% |

**opt-1.3b, separate single-model run, including the exact-match cache**

| Configuration | p50 latency | p95 latency | Avg TTFB¹ | Tokens/s | Peak GPU memory |
|---|---|---|---|---|---|
| FP32 baseline | 1,078 ms | 1,337 ms | 991 ms | 57.29 | 5,608 MB |
| INT8 | 2,802 ms | 2,934 ms | 2,450 ms | 22.83 | 1,556 MB |
| Exact-match cache, cold | 1,079 ms | 1,188 ms | 1,106 ms | 58.72 | 5,608 MB |
| Exact-match cache, warm | 1,078 ms | 1,180 ms | 919 ms | 58.63 | 5,608 MB |

¹ TTFB was not streamed. The runner times each whole generation, so "TTFB"
is close to the full latency.
² Did not fit on the GPU and was partly offloaded to CPU, which is why it is so slow.

What these runs show:

- INT8 consistently cuts GPU memory by about 72% against the FP32 baseline
  for the three models that fit. That is close to the 75% expected going from
  4 bytes to 1 byte per weight.
- For models that fit, bitsandbytes INT8 is slower. The penalty shrinks as
  models grow (+163% at opt-1.3b, +42% at phi-2) because INT8 latency stays at
  about 3 s whatever the size, while FP32 latency grows with size.
- For Mistral-7B, INT8 is what makes the model usable on this GPU: 7.5 GB
  instead of partial CPU offload, and 30× faster.
- The "warm" cache run did not speed anything up: p50 matched the baseline. The
  cache only hits on an identical prompt it has already seen. The runner's
  in-process cache starts empty in each run, so a warm run needs the Redis
  backend (`--redis-url`), and these numbers suggest it was not connected.
  E1 above measures caching properly.

### E4: Cost vs tail latency and scaling (laptop RTX 3080, 16 GB)

![Pareto and scaling](Results/figures/pareto_scaling.png)

| Model | Precision | p50 | p95 | p99 (est.) | Tokens/s | Peak memory | USD / 1M tokens |
|---|---|---|---|---|---|---|---|
| opt-1.3b | FP32 | 1.08 s | 1.18 s | 1.23 s | 58.8 | 5.5 GiB | 2.36 |
| opt-1.3b | INT8 | 2.84 s | 2.96 s | 3.01 s | 22.4 | 1.5 GiB | 6.20 |
| opt-2.7b | FP32 | 2.07 s | 2.19 s | 2.24 s | 30.6 | 10.6 GiB | 4.53 |
| opt-2.7b | INT8 | 3.63 s | 3.87 s | 3.97 s | 17.2 | 2.8 GiB | 8.05 |
| phi-2 | FP32 | 2.17 s | 2.29 s | 2.34 s | 28.9 | 10.4 GiB | 4.80 |
| phi-2 | INT8 | 3.09 s | 3.24 s | 3.30 s | 20.4 | 2.9 GiB | 6.81 |
| Mistral-7B | FP32 (CPU offload) | 86.7 s | 87.1 s | 87.3 s | 0.39 | 13.2 GiB | 354 |
| Mistral-7B | INT8 | 2.83 s | 3.01 s | 3.09 s | 11.9 | 7.4 GiB | 11.69 |

Cheapest precision per model that meets a p99 SLA:

| Model | p99 ≤ 2 s | p99 ≤ 3.5 s | p99 ≤ 5 s |
|---|---|---|---|
| opt-1.3b | FP32 | FP32 | FP32 |
| opt-2.7b | – | FP32 | FP32 |
| phi-2 | – | FP32 | FP32 |
| Mistral-7B | – | INT8 | INT8 |

- **Memory scales linearly**: 3.8 bytes/param for the default-dtype
  baseline (so it was FP32) and 1.06 bytes/param for INT8, with intercepts of
  0.8 GiB and 0.2 GiB for activations and CUDA context.
- **FP32 latency scales as params^0.94** (log-log fit on the three models
  that fit, R² > 0.999), about what memory-bound decoding predicts.
  **bitsandbytes INT8 latency is flat at about 3 s from 1.3B to 7B** (exponent
  ≈ 0): a fixed per-token overhead dominates, not the weight size.
- **Pareto set**: without a quality axis, FP32 opt-1.3b dominates every other
  configuration on cost and latency; smaller is always cheaper. The useful
  question is which precision to use once a model size is chosen for quality.
  For models that fit in FP32 the answer is FP32: INT8 costs 40–160% more per
  token. INT8 pays off only when it is the difference between fitting
  and not fitting: FP32 Mistral-7B costs USD 354 per 1M tokens with CPU offload,
  INT8 USD 11.69, a 30× gap.
- These are single-stream, batch-1 costs from one run of 5 prompts. With
  batching (vLLM, TGI) GPU cost per token drops by an order of magnitude or
  more, and the ranking between precisions may change.

## Discussion

**Where the latency goes.** In E1, the per-request compute of a 350M model is
about 0.4 s, and everything else at higher load is waiting. This is the
single biggest effect in the study: going from 1 to 8 clients costs more p99
latency (+3.0 s) than any optimization saves (INT8: −0.46 s at 8 clients).
A serving stack without batching is capacity-bound, so the first lever is
batching or more replicas, not a faster kernel. The HPA manifests in
`kubernetes/` address exactly this, but they were not part of the measured runs.

**Why INT8 behaves so differently across setups.** Decoding one token reads
every weight once, so it is bound by memory bandwidth. Reading a quarter of the
bytes helps more the larger the model is, which is the CPU trend in E2
(1.01× → 1.70×). bitsandbytes' LLM.int8() on GPU adds mixed-precision
decomposition for outlier features, a fixed overhead that dominates at batch
size 1. That's why its latency is flat at ~3 s across 1.3B–7B. The practical rule:
quantize to fit a model (or to free memory for a larger batch), and measure
before assuming it speeds anything up.

**Perplexity is not the right acceptance test.** A +4% perplexity change sounds
harmless, but greedy decoding amplifies small logit changes: once one token
differs, the rest of the text follows a different path. For anything that
compares outputs against a stored reference (regression tests, cached
evaluations, a semantic cache filled by the FP32 model), the relevant metric
is agreement with the reference model or task accuracy, not perplexity.

**The cache trade-off is set by the data, not the embedder alone.** QQP's
negatives are hard: two questions on the same topic that ask different
things. On such data, any threshold that catches most duplicates also serves
wrong answers. E1's workload had easy negatives and showed zero false hits at
t = 0.90, while E3 says 15% of hits at that threshold would be wrong on
realistic traffic. Tuning a cache on an easy workload gives a misleading result.

**How far the cost numbers go.** The E4 costs are batch-1, single-stream numbers
from 5 prompts. They are good for ranking precisions per model on one GPU.
Absolute dollar values would be several times lower with continuous batching.

## Future work

1. **Batching.** Repeat E1 with continuous batching (vLLM, TGI) on a GPU and compare
   the latency-vs-load curve and cost per token at realistic batch sizes.
2. **Better baselines and quantizers.** Run real FP16/BF16 baselines and weight-only
   methods (GPTQ, AWQ, 4-bit NF4) on 7B–13B models, on the same hardware.
3. **Task-level fidelity.** Measure accuracy on MMLU, GSM8K, or a human/LLM-judge preference
   set, alongside agreement with the FP32 model.
4. **Harder workloads.** Variable-length outputs and open-loop Poisson arrivals to stress
   the tail, with queueing models (M/G/1, M/G/c) fitted to the measured data.
5. **Safer caching.** Add a verification step on hits (cross-encoder or LLM judge),
   evaluate on PAWS-style adversarial paraphrases, and study false-hit rate as the
   cache grows, using approximate nearest-neighbour search.
6. **Autoscaling.** Run the HPA on custom metrics (queue depth, tokens/s) on a GPU cluster
   and measure p99 under bursty load against replica cost.
7. **Repeated runs.** Re-run E4 with per-request logging and several seeds, so its p99 is
   measured rather than estimated and differences come with confidence intervals.

## Reproducing

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt        # + requirements-gpu.txt on Linux/NVIDIA for bitsandbytes and vLLM

python analysis/prepare_data.py        # QQP pairs + load-test workload into data/

# E1: tail latency (~15 min on an M5 Pro): server per cell, results in Results/raw/load_*.json
./scripts/run_load_study.sh            # MODEL=..., THRESHOLD=0.90, CONCURRENCY="1 4 8"
python analysis/latency_distributions.py

python analysis/quantization_tradeoff.py   # E2 (~10 min)
python analysis/cache_sensitivity.py       # E3 (~1 min)
python analysis/pareto_scaling.py          # E4 (reads Results/multi_model_comparison_report.txt)

jupyter nbconvert --to notebook --execute --inplace analysis/inference_tradeoff_study.ipynb
python analysis/make_poster.py             # report.pdf
pytest
```

GPU benchmarks (the E4 data source), from the repo root:

```bash
python -m benchmarks.run_baseline  --model facebook/opt-1.3b --prompts data/prompts.jsonl --metrics out/baseline.json --dtype fp16
python -m benchmarks.run_quantized --model facebook/opt-1.3b --prompts data/prompts.jsonl --metrics out/quantized.json --bnb-int8
./scripts/run_multi_model_bench.sh && python Results/generate_multi_model_report.py
```

Serving:

```bash
# local
MODEL_NAME=facebook/opt-350m QUANTIZE=int8 SEMANTIC_CACHE_THRESHOLD=0.96 uvicorn serving.app:app --port 8000
curl -s localhost:8000/generate -H 'content-type: application/json' -d '{"prompt": "How do I learn Python?", "max_new_tokens": 32}'

# Docker (CPU image)
docker compose up --build
QUANTIZE=int8 SEMANTIC_CACHE_THRESHOLD=0.96 docker compose up

# Kubernetes
kubectl apply -f kubernetes/
```

## Repository layout

```text
analysis/     the four analysis scripts, data prep, poster builder, the notebook, tests
report.pdf    one-page research poster of the study
benchmarks/   GPU benchmark runners, CPU model loader, async load tester
serving/      FastAPI model server used for the measurements
engine/       semantic cache, vLLM server + exact-match cache + metrics (GPU path)
dashboard/    cost-per-token calculator
kubernetes/   Deployment, Service, HPA
grafana/      Prometheus config and dashboards (for engine/serving/api.py)
scripts/      benchmark and load-study drivers
Results/      reports, raw per-request data (raw/), figures (figures/)
data/         prompt set; QQP-derived files are rebuilt by prepare_data.py
docs/         Linux, Docker and multi-model setup notes
```

## Limitations

- E1–E3 ran on CPU, not a GPU server. The queueing and caching effects carry
  over; absolute latencies and the INT8 speed result do not. INT8 dynamic
  quantization on CPU and bitsandbytes INT8 on GPU are different kernels.
- E4 has one run of 5 prompts per configuration and no per-request data, so its
  p99 values are model-based estimates.
- Fidelity is measured against the FP32 model, not against human references.
  OPT base models give low-quality answers either way.
- QQP pairs are judged one-to-one. A live cache compares each query with every
  stored entry, which raises the chance of a false hit as the cache grows.
- The server has no batching. vLLM-style continuous batching would change the
  latency-vs-load curve a lot and is the natural next comparison.
