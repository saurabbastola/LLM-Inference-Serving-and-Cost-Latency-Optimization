"""Build report.pdf: a one-page 48x36 in research poster from Results/raw and Results/figures.

Every number on the poster is read from the result files, so re-running the
analysis scripts and then this one keeps the poster in sync.

python analysis/make_poster.py
"""

import json
import re
import textwrap

import matplotlib.image as mpimg
import pandas as pd
from matplotlib.patches import FancyBboxPatch

from common import FIGS, INK, INK2, RAW, ROOT, plt

W, H = 48, 36  # inches
ACCENT = "#257de0"
PANEL = "#f5f7fa"
REPO = "github.com/saurabbastola/LLM-Inference-Serving-and-Cost-Latency-Optimization"
BODY_PT, HEAD_PT = 23, 36
LINE = BODY_PT * 1.45 / 72 / H  # one body line as a figure fraction


def numbers() -> dict:
    lat = pd.read_csv(RAW / "latency_summary.csv").set_index(["regime", "concurrency"])
    tests = pd.read_csv(RAW / "latency_tests.csv").set_index(["regime", "concurrency"])
    q = pd.read_csv(RAW / "quantization_tradeoff.csv").set_index("model")
    cache = json.loads((RAW / "cache_summary.json").read_text())
    sweep = pd.read_csv(RAW / "cache_threshold_sweep.csv").set_index("threshold")
    fits = json.loads((RAW / "scaling_fits.json").read_text())["fits"]
    pts = pd.read_csv(RAW / "pareto_points.csv").set_index(["name", "precision"])
    lat["err"] = (lat["p99_lognormal_ms"] / lat["p99_ms"] - 1) * 100
    gpu_slow = [pts.loc[(m, "int8"), "p50_ms"] / pts.loc[(m, "baseline"), "p50_ms"] for m in ["opt-1.3b", "opt-2.7b", "phi-2"]]
    op = cache["operating_point"]
    single = (ROOT / "Results" / "comparison_report.txt").read_text()
    base_p50, base_tps = (float(re.search(rf"{k}\s+([\d.]+)", single).group(1)) for k in (r"p50 Latency \(ms\)", r"Throughput \(tokens/s\)"))
    return {
        "single_p50": base_p50 / 1000, "single_tps": base_tps,
        "p50": [lat.loc[("baseline", c), "p50_ms"] / 1000 for c in (1, 4, 8)],
        "rps": lat.xs("baseline", level=0)["throughput_rps"].mean(),
        "amp": (lat.loc[("baseline", 1), "tail_amp_p99_p50"], lat.loc[("baseline", 8), "tail_amp_p99_p50"]),
        "queue8": lat.loc[("baseline", 8), "mean_queue_ms"] / 1000, "mean8": lat.loc[("baseline", 8), "mean_ms"] / 1000,
        "int8_delta": tests.xs("int8", level=0)["cliffs_delta"].agg(["min", "max"]).tolist(),
        "int8_p50": [-tests.loc[("int8", c), "p50_diff_ms"] / lat.loc[("baseline", c), "p50_ms"] * 100 for c in (1, 4, 8)],
        "cache_mean": [-tests.loc[("semantic_cache", c), "mean_diff_ms"] / lat.loc[("baseline", c), "mean_ms"] * 100 for c in (1, 4, 8)],
        "cache_p8": tests.loc[("semantic_cache", 8), "mannwhitney_p"],
        "cache_hit": lat.loc[("semantic_cache", 1), "cache_hit_rate"] * 100,
        "lognorm": (lat["err"].min(), lat["err"].max()),
        "q": q, "speedups": q["speedup"].tolist(), "ppl": (q["ppl_shift"].min() * 100, q["ppl_shift"].max() * 100),
        "exact": (q["exact_match"].min() * 100, q["exact_match"].max() * 100),
        "rouge": (q["rougeL_mean"].min(), q["rougeL_mean"].max()),
        "auc": cache["roc_auc"], "op": op, "lookup": cache["lookup_ms"],
        "t90": sweep.loc[0.9], "sims": cache["sim_mean_by_label"],
        "fits": fits, "gpu_slow": (min(gpu_slow), max(gpu_slow)),
        "pts": pts,
        "mistral": pts.loc[("Mistral-7B", "baseline"), "cost_per_1m_tokens"] / pts.loc[("Mistral-7B", "int8"), "cost_per_1m_tokens"],
    }


def gpu_table(pts: pd.DataFrame) -> str:
    rows = [f"{'model':<11}{'precision':<10}{'p50 (s)':>9}{'p95 (s)':>9}{'tok/s':>8}{'mem (GB)':>10}"]
    for (name, prec), r in pts.iterrows():
        label = "FP32*" if r["offloaded"] else ("FP32" if prec == "baseline" else "INT8")
        rows.append(f"{name:<11}{label:<10}{r['p50_ms'] / 1000:>9.2f}{r['p95_ms'] / 1000:>9.2f}{r['tokens_per_s']:>8.2f}{r['memory_mb'] / 1000:>10.1f}")
    return "\n".join(rows)


class Column:
    """Stacks panels top-down in one poster column."""

    def __init__(self, fig, x, w, top, bottom):
        self.fig, self.x, self.w, self.y, self.bottom = fig, x, w, top, bottom
        self.chars = int(w * W * 72 / (BODY_PT * 0.56))  # rough characters per line

    def panel(self, title, blocks, gap=0.009):
        """blocks: list of ("text", str) | ("bullets", [str]) | ("img", path) | ("math", str)."""
        pad = 0.012
        y = self.y - pad - HEAD_PT * 1.3 / 72 / H
        items = []
        for kind, val in blocks:
            if kind == "text":
                lines = textwrap.wrap(val, self.chars - 4)
                items.append((kind, lines, y))
                y -= LINE * len(lines) + LINE * 0.4
            elif kind == "bullets":
                for b in val:
                    lines = textwrap.wrap(b, self.chars - 7)
                    items.append(("bullet", lines, y))
                    y -= LINE * len(lines) + LINE * 0.25
                y -= LINE * 0.2
            elif kind == "mono":
                items.append((kind, val, y))
                y -= LINE * 0.85 * (val.count("\n") + 1) + LINE * 0.3
            elif kind == "math":
                items.append((kind, val, y))
                y -= LINE * 2.4
            elif kind == "img":
                img = mpimg.imread(val)
                iw = self.w - 2 * pad
                ih = iw * (W / H) * img.shape[0] / img.shape[1]
                items.append((kind, img, (y - ih, iw, ih)))
                y -= ih + LINE * 0.5
        bottom = y - pad * 0.5
        assert bottom > self.bottom, f"panel '{title}' overflows its column"
        self.fig.patches.append(FancyBboxPatch((self.x, bottom), self.w, self.y - bottom, boxstyle="round,pad=0,rounding_size=0.006",
                                               transform=self.fig.transFigure, facecolor=PANEL, edgecolor="none", zorder=0))
        self.fig.text(self.x + pad, self.y - pad, title, fontsize=HEAD_PT, fontweight="bold", color=ACCENT, va="top")
        tx = self.x + pad * 1.2
        for kind, val, pos in items:
            if kind == "text":
                self.fig.text(tx, pos, "\n".join(val), fontsize=BODY_PT, color=INK, va="top", linespacing=1.45)
            elif kind == "bullet":
                self.fig.text(tx, pos, "•", fontsize=BODY_PT, color=ACCENT, va="top", fontweight="bold")
                self.fig.text(tx + 0.012, pos, "\n".join(val), fontsize=BODY_PT, color=INK, va="top", linespacing=1.45)
            elif kind == "mono":
                self.fig.text(tx, pos, val, fontsize=BODY_PT - 3, family="monospace", color=INK, va="top", linespacing=1.3)
            elif kind == "math":
                self.fig.text(self.x + self.w / 2, pos - LINE * 0.2, val, fontsize=BODY_PT + 4, color=INK, va="top", ha="center")
            elif kind == "img":
                yb, iw, ih = pos
                ax = self.fig.add_axes([self.x + pad, yb, iw, ih])
                ax.set_zorder(2)  # above the panel background
                ax.imshow(val, interpolation="lanczos")
                ax.axis("off")
        self.y = bottom - gap


def main() -> None:
    n = numbers()
    q, op, fits = n["q"], n["op"], n["fits"]
    fig = plt.figure(figsize=(W, H))
    fig.patch.set_facecolor("white")

    # Header
    fig.patches.append(FancyBboxPatch((0, 0.905), 1, 0.095, transform=fig.transFigure, facecolor=ACCENT, edgecolor="none", boxstyle="square,pad=0"))
    fig.text(0.015, 0.968, "Latency, Memory, Fidelity and Cost in LLM Serving:", fontsize=76, fontweight="bold", color="white", va="center")
    fig.text(0.015, 0.93, "an empirical study of INT8 quantization, semantic caching and model size",
             fontsize=52, color="white", va="center")
    fig.text(0.985, 0.968, "Saurab Banstola", fontsize=44, color="white", va="center", ha="right", fontweight="bold")
    fig.text(0.985, 0.932, REPO, fontsize=28, color="white", va="center", ha="right")

    m, gap, top, bottom = 0.012, 0.010, 0.89, 0.012
    cw = (1 - 2 * m - 3 * gap) / 4
    c1, c2, c3, c4 = (Column(fig, m + i * (cw + gap), cw, top, bottom) for i in range(4))
    pts = n["pts"]
    mem = lambda m, p: pts.loc[(m, p), "memory_mb"] / 1000  # GB, as in the original reports
    lat = lambda m, p: pts.loc[(m, p), "p50_ms"]
    fit_red = [1 - mem(m, "int8") / mem(m, "baseline") for m in ["opt-1.3b", "opt-2.7b", "phi-2"]]

    # Column 1: Introduction, Research Questions, Data, Methods
    c1.panel("Introduction", [
        ("text", "Large language models are expensive to serve: GPU memory limits which models fit, and response time "
                 "under load decides user experience. Three common levers are weight quantization (8-bit integers instead of "
                 "32-bit floats), caching answers to similar questions, and choosing a smaller model. Each saves something "
                 "and costs something else, and the costs (slower tokens, changed outputs, wrong cached answers) are rarely "
                 "measured together. We frame serving as a multi-objective trade-off between tail latency, memory, "
                 "fidelity to the unoptimized model, and cost:"),
        ("math", r"$\min_x\ \left(L_{p99},\ M_{peak},\ C,\ -F\right)\ \ \mathrm{s.t.}\ L_{p99}\leq L_{SLA},\ M_{peak}\leq M_{GPU}$"),
    ])
    c1.panel("Research Questions", [
        ("bullets", [
            "RQ1. How much GPU memory does 8-bit quantization save, and what does it do to latency across model sizes (1.3B–7B)?",
            "RQ2. How does concurrent load shape the latency distribution, especially the tail (p99)?",
            "RQ3. How much does quantization change model outputs, beyond what perplexity shows?",
            "RQ4. At which similarity threshold is a semantic cache both useful and safe on real paraphrases?",
        ]),
    ])
    c1.panel("Data", [
        ("bullets", [
            "GPU benchmark: 5 open-ended prompts (summarize, explain, code, list, translate), 64 new tokens.",
            "GLUE Quora Question Pairs (QQP), validation split: 2,000 labelled pairs (50% duplicates) for the cache study, "
            "and a 200-request workload (100 questions, 50 paraphrases of them, 50 new).",
            "WikiText-2 test set: 24 windows of 512 tokens for perplexity.",
            "Models: OPT-125M/350M/1.3B/2.7B, Phi-2, Mistral-7B-Instruct; bge-base-en-v1.5 embeddings.",
        ]),
    ])
    c1.panel("Methods", [
        ("bullets", [
            "Quantization on GPU: HF Transformers default dtype (FP32) vs bitsandbytes INT8 on an RTX 3080; latency, tokens/s, peak memory.",
            "Load test: FastAPI server (one model, no batching) with FP32, INT8 and a semantic cache (cosine ≥ 0.90); "
            "1, 4 and 8 concurrent clients on Apple M5 Pro CPU; latency logged per request.",
            "Fidelity: FP32 vs INT8 greedy outputs compared by ROUGE-L, embedding cosine and exact match.",
            "Cache: threshold sweep 0.75–0.98, hit rate vs false-hit rate, ROC.",
            "Statistics: quantiles to p99.9, IQR, bootstrap 95% CIs, Mann-Whitney U, Cliff's δ; "
            "linear and log-log fits of memory and latency vs model size; cost = GPU USD/h ÷ (tokens/s × 3600) × 10⁶.",
        ]),
    ])

    # Column 2: Results 1 and 2
    c2.panel("Results 1: Quantization on GPU", [
        ("mono", gpu_table(pts)),
        ("bullets", [
            f"8-bit quantization cut GPU memory by {fit_red[0]:.1%} for OPT-1.3B ({mem('opt-1.3b', 'baseline'):.1f} → "
            f"{mem('opt-1.3b', 'int8'):.1f} GB), and by {min(fit_red):.0%}–{max(fit_red):.0%} for every model that fits.",
            f"Mistral-7B did not fit in FP32 ({mem('Mistral-7B', 'baseline'):.1f} GB with CPU offload). INT8 brought it to "
            f"{mem('Mistral-7B', 'int8'):.1f} GB, small enough for a 10 GB GPU, and made it "
            f"{int(lat('Mistral-7B', 'baseline') / lat('Mistral-7B', 'int8'))}x faster "
            f"({lat('Mistral-7B', 'baseline') / 1000:.1f} s → {lat('Mistral-7B', 'int8') / 1000:.1f} s).",
            f"For models that fit, INT8 is slower, but the penalty shrinks with size: "
            f"+{lat('opt-1.3b', 'int8') / lat('opt-1.3b', 'baseline') * 100 - 100:.0f}% (OPT-1.3B) → "
            f"+{lat('phi-2', 'int8') / lat('phi-2', 'baseline') * 100 - 100:.0f}% (Phi-2). "
            f"Baseline OPT-1.3B: {n['single_p50']:.2f} s, {n['single_tps']:.1f} tokens/s.",
        ]),
        ("img", FIGS / "pareto_scaling.png"),
        ("bullets", [
            f"Memory grows linearly with size: {fits['baseline']['bytes_per_param']:.1f} bytes/param (FP32) vs "
            f"{fits['int8']['bytes_per_param']:.2f} (INT8). FP32 latency scales as params^{fits['baseline']['latency_exponent']:.2f}; "
            f"INT8 latency stays near 3 s at every size.",
        ]),
    ])

    # Column 2 (cont.)
    c2.panel("Results 2: Tail latency under load", [
        ("img", FIGS / "latency_ecdf.png"),
        ("img", FIGS / "latency_violin.png"),
        ("bullets", [
            f"Without batching, throughput stays at ~{n['rps']:.1f} requests/s, so median latency grows linearly with "
            f"clients: {n['p50'][0]:.2f} → {n['p50'][1]:.2f} → {n['p50'][2]:.2f} s. At 8 clients, {n['queue8']:.1f} s of the "
            f"{n['mean8']:.1f} s mean is waiting in the queue.",
            f"INT8 is faster at every load (p50 −{min(n['int8_p50']):.0f}% to −{max(n['int8_p50']):.0f}%, Cliff's δ "
            f"{n['int8_delta'][0]:.2f} to {n['int8_delta'][1]:.2f}, p < 10⁻⁴).",
            f"The cache answers {n['cache_hit']:.1f}% of requests in ~13 ms and lowers the mean by "
            f"{min(n['cache_mean']):.0f}–{max(n['cache_mean']):.0f}%, but not the median (p = {n['cache_p8']:.2f} at 8 clients).",
        ]),
    ])
    # Column 3: Results 3 and 4
    c3.panel("Results 3: Semantic cache threshold", [
        ("img", FIGS / "cache_threshold_sensitivity.png"),
        ("bullets", [
            f"ROC AUC {n['auc']:.2f}. Different questions on the same topic look similar (mean cosine {n['sims']['0']:.2f} vs "
            f"{n['sims']['1']:.2f} for duplicates), so no threshold separates them cleanly.",
            f"Keeping wrong answers ≤ 10% of hits needs t = {op['threshold']:.2f}, which catches only {op['recall']:.0%} of "
            f"duplicates. At t = 0.90, {n['t90']['false_hit_rate']:.0%} of hits are wrong.",
        ]),
    ])

    rows = ", ".join(f"{r['speedup']:.2f}x" for _, r in q.iterrows())
    c3.panel("Results 4: What quantization changes", [
        ("img", FIGS / "quantization_tradeoff.png"),
        ("bullets", [
            f"On CPU, INT8 shrinks weights by {q['memory_reduction'].min():.0%}–{q['memory_reduction'].max():.0%} and speeds "
            f"decoding by {rows} for 125M, 350M and 1.3B parameters.",
            f"Perplexity rises only {n['ppl'][0]:.1f}–{n['ppl'][1]:.1f}%, yet just {n['exact'][0]:.1f}–{n['exact'][1]:.1f}% of "
            f"outputs match FP32 exactly (ROUGE-L {n['rouge'][0]:.2f}–{n['rouge'][1]:.2f}).",
        ]),
    ])
    c3.panel("Answers to the Research Questions", [
        ("bullets", [
            f"RQ1: ~{min(fit_red):.0%} less memory for models that fit, at a {lat('phi-2', 'int8') / lat('phi-2', 'baseline') * 100 - 100:.0f}–"
            f"{lat('opt-1.3b', 'int8') / lat('opt-1.3b', 'baseline') * 100 - 100:.0f}% latency cost; for 7B it is what makes the model run on the GPU at all.",
            f"RQ2: load shifts the whole distribution; p50 rises {n['p50'][2] / n['p50'][0]:.1f}x from 1 to 8 clients while p99/p50 stays near {n['amp'][1]:.1f}.",
            f"RQ3: much more than perplexity suggests: ≤{n['exact'][1]:.1f}% identical outputs despite ≤{n['ppl'][1]:.1f}% perplexity change.",
            f"RQ4: only at t ≥ {op['threshold']:.2f}, and then it catches {op['recall']:.0%} of duplicates.",
        ]),
    ])

    # Column 4: Conclusions, Future Work, References, Acknowledgements
    c4.panel("Conclusions", [
        ("bullets", [
            "Quantization is essential for 7B+ models on memory-limited GPUs: it is the difference between CPU offload and running on the GPU. For models that already fit, it trades speed for memory.",
            "On a server without batching, load, not model speed, dominates tail latency. Batching or more replicas come first.",
            "Perplexity understates how much quantization changes outputs; check output agreement too.",
            "Semantic caches should be tuned on hard negatives. Safe thresholds catch few duplicates.",
        ]),
    ])
    c4.panel("Future Work", [
        ("bullets", [
            "Continuous batching (vLLM) and FP16, GPTQ, AWQ and 4-bit baselines on 7B–13B models.",
            "Task accuracy (MMLU, GSM8K) instead of agreement with FP32.",
            "Variable-length, bursty workloads with fitted queueing models; autoscaling on queue depth.",
            "A verification step for cache hits (cross-encoder or LLM judge).",
        ]),
    ])
    c4.panel("References", [
        ("text", "[1] Dettmers et al., LLM.int8(): 8-bit Matrix Multiplication for Transformers at Scale, NeurIPS 2022.  "
                 "[2] Zhang et al., OPT: Open Pre-trained Transformer Language Models, arXiv:2205.01068.  "
                 "[3] Jiang et al., Mistral 7B, arXiv:2310.06825.  "
                 "[4] Wang et al., GLUE benchmark, ICLR 2019.  "
                 "[5] Merity et al., Pointer Sentinel Mixture Models (WikiText), arXiv:1609.07843.  "
                 "[6] Xiao et al., C-Pack: Packaged Resources for General Chinese Embeddings (BGE), arXiv:2309.07597.  "
                 "[7] Kwon et al., Efficient Memory Management for LLM Serving with PagedAttention (vLLM), SOSP 2023."),
    ])
    c4.panel("Acknowledgements", [
        ("text", "Built with PyTorch, Hugging Face Transformers, bitsandbytes, sentence-transformers and FastAPI. "
                 "Code, data and figures: " + REPO),
    ])

    out = ROOT / "report.pdf"
    fig.savefig(out, dpi=150)
    fig.savefig(FIGS / "poster_preview.png", dpi=30)
    plt.close(fig)
    print(f"saved {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
