"""Semantic cache threshold sweep on labelled QQP pairs.

Each pair is (cached question, incoming question, label). At threshold t the cache
answers the incoming question whenever cosine(cached, incoming) >= t:
  hit rate        = P(sim >= t)                  -> requests that skip generation
  false-hit rate  = P(label = 0 | sim >= t)      -> hits that return the wrong answer
  recall          = P(sim >= t | label = 1)      -> duplicates we actually catch
Operating point: highest hit rate whose false-hit rate stays <= --max-false-hit.

python analysis/cache_sensitivity.py            (needs data/qqp_pairs.jsonl, see prepare_data.py)
"""

import argparse
import json
import time

import numpy as np
import pandas as pd

from common import COLORS, INK, INK2, RAW, ROOT, save, plt
from engine.caching.semantic_cache import DEFAULT_EMBED_MODEL, load_embedder


def sweep(sim: np.ndarray, y: np.ndarray, thresholds: np.ndarray) -> pd.DataFrame:
    rows = []
    for t in thresholds:
        hit = sim >= t
        tp, fp = int((hit & (y == 1)).sum()), int((hit & (y == 0)).sum())
        rows.append({
            "threshold": round(float(t), 3),
            "hit_rate": hit.mean(),
            "false_hit_rate": fp / max(tp + fp, 1),
            "recall": tp / max((y == 1).sum(), 1),
            "fpr": fp / max((y == 0).sum(), 1),
        })
    return pd.DataFrame(rows)


def auc(fpr: np.ndarray, tpr: np.ndarray) -> float:
    order = np.argsort(fpr)
    return float(np.trapezoid(tpr[order], fpr[order]))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--pairs", default=str(ROOT / "data" / "qqp_pairs.jsonl"))
    p.add_argument("--embed-model", default=DEFAULT_EMBED_MODEL)
    p.add_argument("--max-false-hit", type=float, default=0.10)
    p.add_argument("--bootstrap", type=int, default=1000)
    args = p.parse_args()

    df = pd.read_json(args.pairs, lines=True)
    embed = load_embedder(args.embed_model)
    a, b = embed(df["cached"].tolist()), embed(df["query"].tolist())
    df["sim"] = (a * b).sum(axis=1)
    sim, y = df["sim"].to_numpy(), df["label"].to_numpy()

    # Cost of one cache lookup (single-query embedding), the price paid on every request.
    embed(["warm up"])
    t0 = time.perf_counter()
    for q in df["query"].head(50):
        embed([q])
    lookup_ms = (time.perf_counter() - t0) / 50 * 1000

    grid = sweep(sim, y, np.round(np.arange(0.75, 0.981, 0.01), 3))
    full = sweep(sim, y, np.unique(sim))
    roc_auc = auc(np.r_[0, full["fpr"], 1], np.r_[0, full["recall"], 1])
    ok = grid[grid["false_hit_rate"] <= args.max_false_hit]
    op = (ok.loc[ok["hit_rate"].idxmax()] if len(ok) else grid.iloc[-1]).to_dict()

    # Bootstrap CI for the operating point's false-hit rate and recall.
    rng = np.random.default_rng(0)
    boots = []
    for _ in range(args.bootstrap):
        i = rng.integers(0, len(y), len(y))
        boots.append(sweep(sim[i], y[i], np.array([op["threshold"]])).iloc[0])
    boots = pd.DataFrame(boots)
    ci = {k: [float(boots[k].quantile(0.025)), float(boots[k].quantile(0.975))] for k in ["false_hit_rate", "recall"]}

    RAW.mkdir(parents=True, exist_ok=True)
    grid.to_csv(RAW / "cache_threshold_sweep.csv", index=False)
    summary = {
        "embed_model": args.embed_model, "pairs": len(df), "positives": int(y.sum()),
        "roc_auc": roc_auc, "lookup_ms": lookup_ms, "max_false_hit": args.max_false_hit,
        "operating_point": op, "operating_point_ci95": ci,
        "sim_mean_by_label": df.groupby("label")["sim"].mean().to_dict(),
    }
    (RAW / "cache_summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2), gridspec_kw={"wspace": 0.3})
    ax1.plot(grid["threshold"], grid["hit_rate"], color=COLORS["semantic_cache"])
    ax1.plot(grid["threshold"], grid["false_hit_rate"], color=COLORS["int8"])
    ax1.plot(grid["threshold"], grid["recall"], color=COLORS["baseline"])
    start = grid.iloc[1]  # label where the curves are furthest apart
    for col, name in [("hit_rate", "hit rate"), ("false_hit_rate", "false-hit rate (wrong answers)"), ("recall", "duplicate recall")]:
        ax1.annotate(name, (start["threshold"], start[col]), xytext=(2, 7), textcoords="offset points", color=INK, fontsize=9)
    ax1.axvline(op["threshold"], color=INK2, lw=1, ls="--")
    ax1.annotate(f"t = {op['threshold']:.2f}\nhit {op['hit_rate']:.0%}, false-hit {op['false_hit_rate']:.0%}",
                 (op["threshold"], 0.95), xytext=(-6, 0), textcoords="offset points", ha="right", va="top", fontsize=9, color=INK)
    ax1.set(xlabel="cosine similarity threshold", ylabel="rate", ylim=(0, 1.02), xlim=(0.75, 0.985),
            title="Hit rate vs wrong-answer rate across thresholds")

    ax2.plot(full["fpr"], full["recall"], color=COLORS["baseline"])
    ax2.plot([0, 1], [0, 1], color=INK2, lw=1, ls=":")
    for t in [0.80, 0.85, 0.90, 0.95]:
        r = grid.loc[(grid["threshold"] - t).abs().idxmin()]
        ax2.plot(r["fpr"], r["recall"], "o", ms=7, color=COLORS["baseline"], mec="white", mew=2)
        ax2.annotate(f"{t:.2f}", (r["fpr"], r["recall"]), xytext=(7, -10), textcoords="offset points", fontsize=9, color=INK)
    ax2.set(xlabel="false positive rate (non-duplicates served)", ylabel="true positive rate (duplicates served)",
            title=f"ROC, AUC = {roc_auc:.3f} ({args.embed_model.split('/')[-1]})", xlim=(0, 1), ylim=(0, 1.02))
    save(fig, "cache_threshold_sensitivity.png")

    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    bins = np.linspace(sim.min(), 1, 50)
    for lab, name, c in [(1, "duplicate", "semantic_cache"), (0, "different question", "int8")]:
        ax.hist(sim[y == lab], bins=bins, color=COLORS[c], alpha=0.65, label=name, edgecolor="white", linewidth=0.5)
    ax.axvline(op["threshold"], color=INK2, lw=1, ls="--")
    ax.legend(loc="upper left")
    ax.set(xlabel="cosine similarity", ylabel="pairs", title="Similarity of duplicate vs different question pairs")
    save(fig, "cache_similarity_hist.png")


if __name__ == "__main__":
    main()
