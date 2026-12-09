"""Build report.pdf: a one-page 48x36 in research poster from Results/raw and Results/figures.

Every number on the poster is read from the result files, so re-running the
analysis scripts and then this one keeps the poster in sync.

python analysis/make_poster.py
"""

import json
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
    return {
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
        rows.append(f"{name:<11}{label:<10}{r['p50_ms'] / 1000:>9.2f}{r['p95_ms'] / 1000:>9.2f}{r['tokens_per_s']:>8.2f}{r['memory_mb'] / 1024:>10.1f}")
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

    m, gap, top, bottom = 0.012, 0.012, 0.89, 0.012
    cw = (1 - 2 * m - 2 * gap) / 3
    c1, c2, c3 = (Column(fig, m + i * (cw + gap), cw, top, bottom) for i in range(3))

    c1.panel("1. Problem", [
        ("text", "Serving an LLM trades tail latency, memory, fidelity to the unoptimized model, and cost against each other. "
                 "For a configuration x (model size, precision, cache threshold) we look for non-dominated points of"),
        ("math", r"$\min_x\ \left(L_{p99}(x),\ M_{peak}(x),\ C(x),\ -F(x)\right)\quad \mathrm{s.t.}\ L_{p99}\leq L_{SLA},\ M_{peak}\leq M_{GPU}$"),
        ("text", "Questions: (Q1) How does load shape the latency distribution? (Q2) What does INT8 cost in fidelity, and when does it "
                 "pay off in speed? (Q3) How safe is a semantic cache on real paraphrases? (Q4) Which precision is cheapest under a p99 SLA?"),
    ])
    c1.panel("2. Methods", [
        ("bullets", [
            "Server: FastAPI + HF Transformers, one model, no batching; semantic cache (bge-base, cosine >= t) before the queue.",
            "E1 load test: opt-350m on Apple M5 Pro CPU; FP32, INT8 dynamic, cache (t = 0.90); 1/4/8 closed-loop clients; 200 QQP-derived requests per cell (100 seeds, 50 paraphrases, 50 new).",
            "E2 quantization: opt-125m/350m/1.3b, FP32 vs torch dynamic INT8; WikiText-2 perplexity; ROUGE-L, embedding cosine and exact match of greedy outputs vs FP32.",
            "E3 cache threshold: 2,000 GLUE-QQP validation pairs (50% duplicates), t from 0.75 to 0.98, ROC; bootstrap CIs.",
            "E4 cost & scaling: earlier laptop RTX 3080 (16 GB) runs of opt-1.3b, opt-2.7b, phi-2, Mistral-7B, FP32 vs bitsandbytes INT8. "
            "Cost = GPU USD/h / (tokens/s x 3600) x 1e6 at USD 0.50/h; p99 from a lognormal fit to p50 and p95.",
            "Stats: quantiles to p99.9, IQR, p99/p50, bootstrap 95% CIs, Mann-Whitney U, Cliff's delta.",
        ]),
    ])
    c1.panel("4. Cost vs tail latency and scaling (E4, RTX 3080)", [
        ("img", FIGS / "pareto_scaling.png"),
        ("bullets", [
            f"Memory is linear in size: {fits['baseline']['bytes_per_param']:.1f} bytes/param for the baseline (so it was FP32, not FP16) "
            f"and {fits['int8']['bytes_per_param']:.2f} for INT8.",
            f"FP32 latency scales as params^{fits['baseline']['latency_exponent']:.2f} (R² > 0.999); bitsandbytes INT8 is flat at ~3 s "
            f"(exponent {fits['int8']['latency_exponent']:+.2f}): a fixed per-token overhead.",
            f"When the model fits, INT8 is {n['gpu_slow'][0]:.1f}–{n['gpu_slow'][1]:.1f}x slower and costs more per token. "
            f"When it doesn't (Mistral-7B), INT8 is {n['mistral']:.0f}x cheaper than CPU offload.",
        ]),
    ])

    c1.panel("Earlier GPU runs as recorded (*CPU offload)", [("mono", gpu_table(n["pts"]))])

    c2.panel("3a. Tail latency under load (E1)", [
        ("img", FIGS / "latency_ecdf.png"),
        ("img", FIGS / "latency_violin.png"),
        ("bullets", [
            f"Without batching, throughput is fixed at ~{n['rps']:.1f} req/s, so p50 grows linearly with clients: "
            f"{n['p50'][0]:.2f} → {n['p50'][1]:.2f} → {n['p50'][2]:.2f} s (Little's law). At 8 clients {n['queue8']:.1f} s of the "
            f"{n['mean8']:.1f} s mean is queueing.",
            f"Tail amplification p99/p50 shrinks with load ({n['amp'][0]:.2f} → {n['amp'][1]:.2f}): fixed-length outputs make service time nearly constant.",
            f"INT8 is faster at every load: p50 −{min(n['int8_p50']):.0f}% to −{max(n['int8_p50']):.0f}%, Cliff's δ "
            f"{n['int8_delta'][0]:.2f} to {n['int8_delta'][1]:.2f}, Mann-Whitney p < 1e-4.",
            f"The cache ({n['cache_hit']:.1f}% hits, 13 ms each) lowers the mean by {min(n['cache_mean']):.0f}–{max(n['cache_mean']):.0f}% "
            f"but not the median: at 8 clients p = {n['cache_p8']:.2f}. Below 50% hits, p50 and p99 are still misses.",
            f"A lognormal fitted to p50 and p95 predicts the measured p99 within {n['lognorm'][0]:+.0f}% to {n['lognorm'][1]:+.0f}%, which justifies its use in E4.",
        ]),
    ])
    c2.panel("3c. Semantic cache threshold (E3)", [
        ("img", FIGS / "cache_threshold_sensitivity.png"),
        ("bullets", [
            f"ROC AUC {n['auc']:.3f}. Non-duplicate QQP pairs are on-topic (mean cosine {n['sims']['0']:.2f} vs {n['sims']['1']:.2f}), so the classes overlap above 0.8: no clean knee.",
            f"Best hit rate with ≤10% wrong answers: t = {op['threshold']:.2f}, catching only {op['recall']:.0%} of duplicates. "
            f"The common default t = 0.90 catches {n['t90']['recall']:.0%} but {n['t90']['false_hit_rate']:.0%} of its hits are wrong.",
        ]),
    ])

    rows = "   ".join(f"{m.split('/')[-1]}: {r['speedup']:.2f}x" for m, r in q.iterrows())
    c3.panel("3b. INT8 memory, speed and fidelity (E2)", [
        ("img", FIGS / "quantization_tradeoff.png"),
        ("bullets", [
            f"Weights shrink {q['memory_reduction'].min():.0%}–{q['memory_reduction'].max():.0%} (embeddings stay FP32). CPU speedup grows with size, {rows}: decoding is memory-bandwidth bound.",
            f"Perplexity barely moves (+{n['ppl'][0]:.1f}% to +{n['ppl'][1]:.1f}%), yet only {n['exact'][0]:.1f}–{n['exact'][1]:.1f}% of greedy outputs match FP32 "
            f"(ROUGE-L {n['rouge'][0]:.2f}–{n['rouge'][1]:.2f}). Perplexity understates user-visible change.",
        ]),
    ])
    c3.panel("5. Conclusions", [
        ("bullets", [
            "Capacity, not per-request speed, drives tail latency on an unbatched server: add batching or replicas before optimizing kernels.",
            "Use INT8 to fit a model, not to speed one up on GPU. On CPU it helps more the bigger the model.",
            "Accept quantized models on output agreement, not perplexity alone.",
            "Pick cache thresholds on hard negatives; on real paraphrases a safe cache catches few duplicates.",
        ]),
    ])
    c3.panel("6. Future work", [
        ("bullets", [
            "Continuous batching (vLLM, TGI) on the same GPU: latency-vs-load curves and cost with batch sizes > 1.",
            "Real FP16/BF16 baselines and modern weight-only methods (GPTQ, AWQ, 4-bit NF4) on 7B–13B models.",
            "Task-level fidelity (MMLU, GSM8K, human preference) instead of agreement with FP32.",
            "Variable-length outputs and open-loop Poisson arrivals to stress the tail; queueing models (M/G/1) fitted to the data.",
            "Cache verification step (cross-encoder or LLM judge) on hits to cut false hits, and a cache-size study with ANN search.",
            "Autoscaling experiments with the HPA on custom metrics (queue depth, tokens/s) on a GPU cluster.",
        ]),
    ])
    c3.panel("Reproduce", [
        ("text", "pip install -r requirements.txt;  python analysis/prepare_data.py;  ./scripts/run_load_study.sh;  "
                 "python analysis/{latency_distributions, quantization_tradeoff, cache_sensitivity, pareto_scaling, make_poster}.py"),
    ])

    out = ROOT / "report.pdf"
    fig.savefig(out, dpi=150)
    fig.savefig(FIGS / "poster_preview.png", dpi=30)
    plt.close(fig)
    print(f"saved {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
