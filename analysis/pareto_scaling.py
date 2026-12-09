"""Cost vs tail latency across model sizes (RTX 3080 runs), Pareto frontier and scaling fits.

Input is Results/multi_model_comparison_report.txt (those runs kept only p50/p95, mean
TTFB, mean tokens/s and peak memory). Derived quantities:
  cost per 1M tokens = GPU $/h / (tokens/s * 3600) * 1e6, single stream, batch 1
  p99 = lognormal extrapolation from p50 and p95 (checked against measured p99 in latency_distributions.py)
Scaling fits: peak memory = a + b * params (b ~ bytes per parameter), log p50 = c + k * log params.

python analysis/pareto_scaling.py [--gpu-cost-per-hour 0.50]
"""

import argparse
import json
import re

import numpy as np
import pandas as pd

from common import COLORS, INK, INK2, RAW, ROOT, save, plt
from latency_distributions import lognormal_p99
from dashboard.cost_calculator import CostCalculator

REPORT = ROOT / "Results" / "multi_model_comparison_report.txt"
PARAMS_B = {"facebook_opt-1.3b": 1.32, "facebook_opt-2.7b": 2.65, "microsoft_phi-2": 2.78, "mistralai_Mistral-7B-Instruct-v0.2": 7.24}
SHORT = {"facebook_opt-1.3b": "opt-1.3b", "facebook_opt-2.7b": "opt-2.7b", "microsoft_phi-2": "phi-2", "mistralai_Mistral-7B-Instruct-v0.2": "Mistral-7B"}
# The old notes say "RTX 3080 10 GB", but FP32 opt-2.7b peaked at 10.6 GiB, which a 10 GB card cannot hold.
# The runs were on a Razer/Lambda laptop, whose RTX 3080 has 16 GB, so 16 GB is used here.
GPU_MEM_GB = 16.0
FIELDS = {"p50 Latency": "p50_ms", "p95 Latency": "p95_ms", "Avg TTFB": "ttfb_ms", "Throughput": "tokens_per_s", "GPU Memory": "memory_mb"}


def parse_report(path=REPORT) -> pd.DataFrame:
    rows, model, cfg = [], None, None
    for line in path.read_text().splitlines():
        if m := re.match(r"MODEL: (\S+)", line):
            model = m.group(1)
        elif line.startswith("Baseline Configuration"):
            cfg = {"model": model, "precision": "baseline"}
            rows.append(cfg)
        elif line.startswith("Quantized (8-bit) Configuration"):
            cfg = {"model": model, "precision": "int8"}
            rows.append(cfg)
        elif cfg and (m := re.match(r"\s+([A-Za-z0-9 ]+): ([\d.]+)", line)) and m.group(1) in FIELDS:
            cfg[FIELDS[m.group(1)]] = float(m.group(2))
        elif line.startswith("Quantization Impact") or line.startswith("CROSS-MODEL"):
            cfg = None
    df = pd.DataFrame(rows)
    assert len(df) == 8 and df.notna().all().all(), "report format changed"
    return df


def pareto_mask(cost: np.ndarray, lat: np.ndarray) -> np.ndarray:
    return np.array([not np.any((cost <= c) & (lat <= l) & ((cost < c) | (lat < l))) for c, l in zip(cost, lat)])


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--gpu-cost-per-hour", type=float, default=CostCalculator.GPU_COSTS["rtx_3080"])
    p.add_argument("--sla-s", type=float, nargs="+", default=[2.0, 3.5, 5.0])
    args = p.parse_args()

    df = parse_report()
    df["params_b"] = df["model"].map(PARAMS_B)
    df["name"] = df["model"].map(SHORT)
    df["memory_gb"] = df["memory_mb"] / 1024
    df["p99_est_ms"] = [lognormal_p99(a, b) for a, b in zip(df["p50_ms"], df["p95_ms"])]
    df["cost_per_1m_tokens"] = args.gpu_cost_per_hour / (df["tokens_per_s"] * 3600) * 1e6
    # FP32 Mistral-7B (~27 GiB of weights) did not fit and was partly offloaded to CPU (noted in the original runs).
    df["offloaded"] = (df["precision"] == "baseline") & (df["params_b"] * 4 * 1e9 / 2**30 > GPU_MEM_GB)
    df["pareto"] = pareto_mask(df["cost_per_1m_tokens"].to_numpy(), df["p99_est_ms"].to_numpy())

    fits = {}
    for prec in ["baseline", "int8"]:
        d = df[(df.precision == prec) & ~df.offloaded]
        b, a = np.polyfit(d["params_b"], d["memory_gb"], 1)
        k, c = np.polyfit(np.log(d["params_b"]), np.log(d["p50_ms"]), 1)
        pred = np.exp(c) * d["params_b"] ** k
        r2 = 1 - np.sum((np.log(d["p50_ms"]) - np.log(pred)) ** 2) / np.sum((np.log(d["p50_ms"]) - np.log(d["p50_ms"]).mean()) ** 2)
        fits[prec] = {"n": len(d), "bytes_per_param": b * 1.0737, "mem_intercept_gb": a,  # GiB/B-params -> bytes/param
                      "latency_exponent": k, "latency_log_r2": r2}

    # Without a quality axis the smallest model always wins, so pick the best precision per model size.
    sla = []
    for s in args.sla_s:
        for name, g in df.groupby("name", sort=False):
            ok = g[g["p99_est_ms"] <= s * 1000]
            best = ok.loc[ok["cost_per_1m_tokens"].idxmin()] if len(ok) else None
            sla.append({"sla_p99_s": s, "model": name, "best_precision": None if best is None else best["precision"],
                        "cost_per_1m_tokens": None if best is None else round(float(best["cost_per_1m_tokens"]), 2)})

    RAW.mkdir(parents=True, exist_ok=True)
    df.to_csv(RAW / "pareto_points.csv", index=False, float_format="%.4g")
    (RAW / "scaling_fits.json").write_text(json.dumps({"gpu_cost_per_hour": args.gpu_cost_per_hour, "fits": fits, "sla": sla}, indent=1))
    print(df[["name", "precision", "p50_ms", "p95_ms", "p99_est_ms", "tokens_per_s", "memory_gb", "cost_per_1m_tokens", "pareto", "offloaded"]].round(2).to_string(index=False))
    print(json.dumps(fits, indent=1))
    print(pd.DataFrame(sla).pivot(index="model", columns="sla_p99_s", values="best_precision").to_string())

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 4.8), gridspec_kw={"wspace": 0.25})
    for name, g in df.groupby("name", sort=False):  # one segment per model: what switching precision does
        ax1.plot(g["cost_per_1m_tokens"], g["p99_est_ms"] / 1000, color=INK2, lw=0.8, zorder=1)
    for prec, label in [("baseline", "default-dtype baseline (FP32)"), ("int8", "INT8 (bitsandbytes)")]:
        d = df[df.precision == prec]
        ax1.scatter(d["cost_per_1m_tokens"], d["p99_est_ms"] / 1000, s=70, color=COLORS[prec], edgecolor="white", linewidth=2, label=label, zorder=3)
    # Hand-placed labels: the 2.7B baselines sit on top of each other, so they share one.
    labels = {("opt-1.3b", "baseline"): ("opt-1.3b", (8, -3), "left"), ("opt-2.7b", "baseline"): ("opt-2.7b, phi-2", (10, -12), "left"),
              ("opt-1.3b", "int8"): ("opt-1.3b", (-9, -4), "right"), ("phi-2", "int8"): ("phi-2", (-8, 2), "right"),
              ("opt-2.7b", "int8"): ("opt-2.7b", (-8, 4), "right"), ("Mistral-7B", "int8"): ("Mistral-7B", (8, -3), "left"),
              ("Mistral-7B", "baseline"): ("Mistral-7B (CPU offload)", (-8, -12), "right")}
    for _, r in df.iterrows():
        if (r["name"], r["precision"]) in labels:
            text, off, ha = labels[(r["name"], r["precision"])]
            ax1.annotate(text, (r["cost_per_1m_tokens"], r["p99_est_ms"] / 1000), xytext=off, textcoords="offset points", ha=ha, fontsize=8.5, color=INK)
    ax1.set(xscale="log", yscale="log", xlim=(1, 1000), ylim=(0.8, 150))
    for s in args.sla_s:
        ax1.axhline(s, color=INK2, lw=0.8, ls=":")
        ax1.annotate(f"SLA {s:g}s", (950, s), xytext=(0, 2), textcoords="offset points", ha="right", fontsize=8, color=INK2)
    ax1.set(xlabel=f"cost per 1M generated tokens (USD, RTX 3080 at ${args.gpu_cost_per_hour:.2f}/h, batch 1)",
            ylabel="p99 latency (s, lognormal estimate)", title="Cost vs tail latency, FP32 and INT8 per model")
    ax1.legend(loc="upper left")

    xs = np.linspace(0, 8, 50)
    for prec, label in [("baseline", "FP32"), ("int8", "INT8")]:
        d = df[df.precision == prec]
        ax2.scatter(d.loc[~d.offloaded, "params_b"], d.loc[~d.offloaded, "memory_gb"], s=70, color=COLORS[prec], edgecolor="white", linewidth=2, zorder=3)
        ax2.scatter(d.loc[d.offloaded, "params_b"], d.loc[d.offloaded, "memory_gb"], s=70, facecolor="white", edgecolor=COLORS[prec], linewidth=2, zorder=3)
        f = fits[prec]
        ax2.plot(xs, f["mem_intercept_gb"] + f["bytes_per_param"] / 1.0737 * xs, color=COLORS[prec], lw=1.5)
        ax2.annotate(f"{label}: {f['bytes_per_param']:.1f} bytes/param", (xs[-1], f["mem_intercept_gb"] + f["bytes_per_param"] / 1.0737 * xs[-1]),
                     xytext=(-4, 6), textcoords="offset points", ha="right", fontsize=9, color=INK)
    ax2.axhline(GPU_MEM_GB, color=INK2, lw=1, ls="--")
    ax2.annotate("GPU memory (16 GB laptop RTX 3080)", (0.1, GPU_MEM_GB), xytext=(0, 4), textcoords="offset points", fontsize=8.5, color=INK2)
    ax2.annotate("FP32 Mistral-7B: capped,\nrest offloaded to CPU", (7.24, df.loc[df.offloaded, "memory_gb"].iloc[0]),
                 xytext=(-8, -4), textcoords="offset points", ha="right", va="top", fontsize=8.5, color=INK)
    ax2.set(xlabel="parameters (billions)", ylabel="peak GPU memory (GiB)", xlim=(0, 8), ylim=(0, 32),
            title="Memory scaling: linear fit per precision")
    save(fig, "pareto_scaling.png")


if __name__ == "__main__":
    main()
