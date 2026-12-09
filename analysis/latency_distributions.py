"""Tail-latency statistics and plots from the load study (Results/raw/load_<regime>_c<N>.json).

Per regime x concurrency: p50/p90/p95/p99/p99.9, IQR, tail amplification p99/p50,
a bootstrap 95% CI on p99, and a check of how well a lognormal fitted to p50 and
p95 alone predicts p99 (the trick pareto_scaling.py uses for runs that only kept p50/p95).

python analysis/latency_distributions.py
"""

import json

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu, norm

from common import COLORS, INK, INK2, LABELS, RAW, save, plt

QS = [50, 90, 95, 99, 99.9]
ORDER = ["baseline", "int8", "semantic_cache"]


def load() -> pd.DataFrame:
    rows = []
    for f in sorted(RAW.glob("load_*_c*.json")):
        d = json.loads(f.read_text())
        for r in d["requests"]:
            rows.append(dict(r, regime=d["regime"], concurrency=d["concurrency"], wall_s=d["wall_s"]))
    if not rows:
        raise SystemExit("no load results in Results/raw; run scripts/run_load_study.sh first")
    return pd.DataFrame(rows)


def lognormal_p99(p50: float, p95: float) -> float:
    """p99 of the lognormal whose median is p50 and whose 95th percentile is p95."""
    sigma = np.log(p95 / p50) / norm.ppf(0.95)
    return float(p50 * np.exp(norm.ppf(0.99) * sigma))


def summarize(df: pd.DataFrame, n_boot: int = 2000) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    out = []
    for (regime, conc), g in df.groupby(["regime", "concurrency"]):
        x = g["client_latency_ms"].to_numpy()
        q = dict(zip(QS, np.percentile(x, QS)))
        boot = np.percentile(rng.choice(x, (n_boot, len(x))), 99, axis=1)
        out.append({
            "regime": regime, "concurrency": conc, "n": len(x),
            "mean_ms": x.mean(), "p50_ms": q[50], "p90_ms": q[90], "p95_ms": q[95], "p99_ms": q[99], "p999_ms": q[99.9],
            "p99_ci_low": np.percentile(boot, 2.5), "p99_ci_high": np.percentile(boot, 97.5),
            "iqr_ms": np.subtract(*np.percentile(x, [75, 25])),
            "tail_amp_p99_p50": q[99] / q[50],
            "p99_lognormal_ms": lognormal_p99(q[50], q[95]),
            "cache_hit_rate": g["cache_hit"].mean(),
            "mean_queue_ms": g["queue_ms"].mean(),
            "throughput_rps": len(x) / g["wall_s"].iloc[0],
            "tokens_per_s": g["generated_tokens"].sum() / g["wall_s"].iloc[0],
        })
    s = pd.DataFrame(out)
    s["regime"] = pd.Categorical(s["regime"], ORDER)
    return s.sort_values(["concurrency", "regime"]).reset_index(drop=True)


def compare_to_baseline(df: pd.DataFrame, n_boot: int = 2000) -> pd.DataFrame:
    """Each regime vs FP32 at the same load: Mann-Whitney U, Cliff's delta, bootstrap CI of the p50 and mean difference."""
    rng = np.random.default_rng(1)
    out = []
    for c in sorted(df["concurrency"].unique()):
        base = df[(df.regime == "baseline") & (df.concurrency == c)]["client_latency_ms"].to_numpy()
        for regime in ORDER[1:]:
            x = df[(df.regime == regime) & (df.concurrency == c)]["client_latency_ms"].to_numpy()
            if not len(x) or not len(base):
                continue
            u, p = mannwhitneyu(x, base, alternative="two-sided")
            bx, bb = rng.choice(x, (n_boot, len(x))), rng.choice(base, (n_boot, len(base)))
            d50 = np.median(bx, axis=1) - np.median(bb, axis=1)
            dmean = bx.mean(axis=1) - bb.mean(axis=1)
            out.append({
                "regime": regime, "concurrency": c,
                "p50_diff_ms": np.median(x) - np.median(base),
                "p50_diff_ci_low": np.percentile(d50, 2.5), "p50_diff_ci_high": np.percentile(d50, 97.5),
                "mean_diff_ms": x.mean() - base.mean(),
                "mean_diff_ci_low": np.percentile(dmean, 2.5), "mean_diff_ci_high": np.percentile(dmean, 97.5),
                "cliffs_delta": 2 * u / (len(x) * len(base)) - 1,  # P(x > base) - P(x < base); negative = faster
                "mannwhitney_p": p,
            })
    return pd.DataFrame(out)


def plot_ecdf(df: pd.DataFrame) -> None:
    concs = sorted(df["concurrency"].unique())
    fig, axes = plt.subplots(1, len(concs), figsize=(4.2 * len(concs), 3.8), sharey=True)
    for ax, c in zip(np.atleast_1d(axes), concs):
        for regime in ORDER:
            x = np.sort(df[(df.regime == regime) & (df.concurrency == c)]["client_latency_ms"].to_numpy() / 1000)
            if len(x):
                ax.step(x, np.arange(1, len(x) + 1) / len(x), where="post", color=COLORS[regime], label=LABELS[regime])
        ax.axhline(0.99, color=INK2, lw=0.8, ls=":")
        ax.set_xscale("log")
        ax.set(title=f"{c} concurrent client{'s' if c > 1 else ''}", xlabel="end-to-end latency (s, log)")
    axes[0].set_ylabel("fraction of requests ≤ x")
    axes[0].annotate("p99", (axes[0].get_xlim()[0], 0.99), xytext=(3, -11), textcoords="offset points", fontsize=8, color=INK2)
    axes[0].legend(loc="center left", bbox_to_anchor=(0.02, 0.45))
    fig.suptitle("Latency ECDF by regime and load", x=0.01, y=1.06, ha="left", fontweight="bold")
    save(fig, "latency_ecdf.png")


def plot_violin(df: pd.DataFrame, s: pd.DataFrame) -> None:
    concs = sorted(df["concurrency"].unique())
    fig, ax = plt.subplots(figsize=(10, 4.2))
    width, gap = 0.26, 0.04
    for i, c in enumerate(concs):
        for j, regime in enumerate(ORDER):
            x = df[(df.regime == regime) & (df.concurrency == c)]["client_latency_ms"].to_numpy() / 1000
            if not len(x):
                continue
            pos = i + (j - 1) * (width + gap)
            v = ax.violinplot(np.log10(x), [pos], widths=width, showextrema=False)
            for b in v["bodies"]:
                b.set(facecolor=COLORS[regime], edgecolor="white", alpha=0.75)
            row = s[(s.regime == regime) & (s.concurrency == c)].iloc[0]
            for q, mk in [("p50_ms", "_"), ("p95_ms", "_"), ("p99_ms", "_")]:
                ax.plot(pos, np.log10(row[q] / 1000), mk, color=INK, ms=12 if q == "p50_ms" else 7, mew=2 if q == "p50_ms" else 1.2)
    ax.set_xticks(range(len(concs)), [f"{c} client{'s' if c > 1 else ''}" for c in concs])
    ticks = [0.01, 0.03, 0.1, 0.3, 1, 3, 10]
    ax.set_ylim(np.log10(0.008), np.log10(20))
    ax.set_yticks(np.log10(ticks), [f"{t:g}" for t in ticks])
    ax.set_ylabel("latency (s, log)")
    ax.grid(axis="x", visible=False)
    for regime in ORDER:
        ax.plot([], [], "s", color=COLORS[regime], ms=9, label=LABELS[regime])
    ax.plot([], [], "_", color=INK, ms=10, mew=2, label="ticks: p50 (wide), p95, p99")
    ax.legend(loc="upper left", ncol=4)
    ax.set_title("Latency per regime: without batching, queueing shifts the whole distribution up with load")
    save(fig, "latency_violin.png")


def main() -> None:
    df = load()
    s = summarize(df)
    s.to_csv(RAW / "latency_summary.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 200)
    print(s[["regime", "concurrency", "n", "p50_ms", "p95_ms", "p99_ms", "p999_ms", "iqr_ms",
             "tail_amp_p99_p50", "p99_lognormal_ms", "cache_hit_rate", "throughput_rps"]].round(2).to_string(index=False))
    tests = compare_to_baseline(df)
    tests.to_csv(RAW / "latency_tests.csv", index=False, float_format="%.4g")
    print(tests.round(4).to_string(index=False))
    plot_ecdf(df)
    plot_violin(df, s)


if __name__ == "__main__":
    main()
