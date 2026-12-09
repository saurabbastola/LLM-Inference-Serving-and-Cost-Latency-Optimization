"""FP32 vs INT8 (dynamic, per-Linear) on CPU: memory, speed and output quality per model size.

Quality is measured two ways:
  - perplexity on WikiText-2 test (non-overlapping 512-token windows)
  - agreement of INT8 greedy outputs with FP32 greedy outputs on the same prompts:
    ROUGE-L F1, cosine similarity of output embeddings, exact-match rate

python analysis/quantization_tradeoff.py --models facebook/opt-125m facebook/opt-350m facebook/opt-1.3b
"""

import argparse
import json
import math
import time

import numpy as np
import pandas as pd
import torch
from datasets import load_dataset
from rouge_score import rouge_scorer

from common import COLORS, INK, LABELS, RAW, ROOT, save, plt
from benchmarks.run_utils import load_cpu_model, weight_bytes
from engine.caching.semantic_cache import load_embedder


@torch.inference_mode()
def perplexity(model, ids: torch.Tensor, windows: int, ctx: int = 512) -> float:
    nll, count = 0.0, 0
    for i in range(windows):
        chunk = ids[:, i * ctx:(i + 1) * ctx]
        loss = model(chunk, labels=chunk).loss
        nll += loss.item() * (chunk.shape[1] - 1)
        count += chunk.shape[1] - 1
    return math.exp(nll / count)


@torch.inference_mode()
def generate_all(model, tok, prompts, max_new_tokens: int):
    outs, n_tokens, elapsed = [], 0, 0.0
    for p in prompts:
        ids = tok(p, return_tensors="pt")
        t0 = time.perf_counter()
        out = model.generate(**ids, max_new_tokens=max_new_tokens, do_sample=False)
        elapsed += time.perf_counter() - t0
        new = out[0, ids["input_ids"].shape[1]:]
        n_tokens += len(new)
        outs.append(tok.decode(new, skip_special_tokens=True))
    return outs, n_tokens / elapsed


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--models", nargs="+", default=["facebook/opt-125m", "facebook/opt-350m", "facebook/opt-1.3b"])
    p.add_argument("--prompts", type=int, default=40)
    p.add_argument("--max-new-tokens", type=int, default=48)
    p.add_argument("--ppl-windows", type=int, default=24)
    p.add_argument("--threads", type=int, default=8)
    p.add_argument("--plot-only", action="store_true", help="redraw the figure from the saved CSV")
    args = p.parse_args()
    if args.plot_only:
        return plot(pd.read_csv(RAW / "quantization_tradeoff.csv"))
    torch.set_num_threads(args.threads)

    text = "\n\n".join(load_dataset("Salesforce/wikitext", "wikitext-2-raw-v1", split="test")["text"])
    workload = [json.loads(line) for line in open(ROOT / "data" / "workload.jsonl")]
    prompts = [w["prompt"] for w in workload if w["kind"] == "seed"][: args.prompts]
    embed = load_embedder()
    rouge = rouge_scorer.RougeScorer(["rougeL"])

    rows, outputs = [], {}
    for name in args.models:
        res = {}
        for mode in ["none", "int8"]:
            model, tok = load_cpu_model(name, mode)
            ids = tok(text, return_tensors="pt")["input_ids"]
            outs, tps = generate_all(model, tok, prompts, args.max_new_tokens)
            res[mode] = {
                "weight_mb": weight_bytes(model) / 1e6,
                "params_m": sum(p.numel() for p in model.parameters()) / 1e6 if mode == "none" else None,
                "ppl": perplexity(model, ids, args.ppl_windows),
                "tokens_per_s": tps,
                "outputs": outs,
            }
            print(f"{name} {mode}: {res[mode]['weight_mb']:.0f} MB, ppl {res[mode]['ppl']:.2f}, {tps:.1f} tok/s", flush=True)
            del model

        fp, q = res["none"], res["int8"]
        rl = [rouge.score(a, b)["rougeL"].fmeasure for a, b in zip(fp["outputs"], q["outputs"])]
        ea, eb = embed(fp["outputs"]), embed(q["outputs"])
        cos = (ea * eb).sum(axis=1)
        rows.append({
            "model": name, "params_m": fp["params_m"],
            "fp32_weight_mb": fp["weight_mb"], "int8_weight_mb": q["weight_mb"],
            "memory_reduction": 1 - q["weight_mb"] / fp["weight_mb"],
            "fp32_tokens_per_s": fp["tokens_per_s"], "int8_tokens_per_s": q["tokens_per_s"],
            "speedup": q["tokens_per_s"] / fp["tokens_per_s"],
            "fp32_ppl": fp["ppl"], "int8_ppl": q["ppl"], "ppl_shift": q["ppl"] / fp["ppl"] - 1,
            "rougeL_mean": float(np.mean(rl)), "rougeL_p10": float(np.percentile(rl, 10)),
            "cosine_mean": float(cos.mean()), "cosine_p10": float(np.percentile(cos, 10)),
            "exact_match": float(np.mean([a == b for a, b in zip(fp["outputs"], q["outputs"])])),
        })
        outputs[name] = [{"prompt": pr, "fp32": a, "int8": b} for pr, a, b in zip(prompts, fp["outputs"], q["outputs"])]

    df = pd.DataFrame(rows)
    RAW.mkdir(parents=True, exist_ok=True)
    df.to_csv(RAW / "quantization_tradeoff.csv", index=False, float_format="%.4g")
    (RAW / "quantization_outputs.json").write_text(json.dumps(outputs, indent=1))
    print(df.round(3).to_string(index=False))

    plot(df)

def plot(df: pd.DataFrame) -> None:
    names = [m.split("/")[-1] for m in df["model"]]
    x = np.arange(len(df))
    w = 0.38
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.6), gridspec_kw={"wspace": 0.25, "hspace": 0.4})
    axes = axes.ravel()
    for ax, (col_fp, col_q, title, fmt) in zip(axes[:2], [
        ("fp32_weight_mb", "int8_weight_mb", "Weight footprint (MB)", "{:.0f}"),
        ("fp32_tokens_per_s", "int8_tokens_per_s", "Decode throughput (tokens/s)", "{:.0f}"),
    ]):
        for off, col, regime in [(-w / 2, col_fp, "baseline"), (w / 2, col_q, "int8")]:
            bars = ax.bar(x + off, df[col], w - 0.02, color=COLORS[regime], label=LABELS[regime])
            ax.bar_label(bars, [fmt.format(v) for v in df[col]], fontsize=8, color=INK, padding=2)
        ax.set_xticks(x, names)
        ax.set_title(title)
        ax.grid(axis="x", visible=False)
    axes[0].legend(loc="upper left")

    bars = axes[2].bar(x, df["ppl_shift"] * 100, 0.55, color=COLORS["int8"])
    axes[2].bar_label(bars, [f"{v:+.1f}%" for v in df["ppl_shift"] * 100], fontsize=8, color=INK, padding=2)
    axes[2].axhline(0, color=INK, lw=0.8)
    axes[2].set_xticks(x, names)
    axes[2].set_title("WikiText-2 perplexity change, INT8 vs FP32 (%)")
    axes[2].grid(axis="x", visible=False)

    for col, lo, label, marker in [("rougeL_mean", "rougeL_p10", "ROUGE-L", "o"), ("cosine_mean", "cosine_p10", "embedding cosine", "s")]:
        axes[3].plot(x, df[col], marker=marker, color=COLORS["int8"], ms=8, mec="white", mew=2, ls="-" if marker == "o" else "--")
        axes[3].annotate(label, (x[-1], df[col].iloc[-1]), xytext=(8, 0), textcoords="offset points", va="center", fontsize=9, color=INK)
    axes[3].set_xticks(x, names)
    axes[3].set(ylim=(0, 1.05), xlim=(-0.3, len(x) - 0.3 + 0.9), title="INT8 output agreement with FP32 (mean)")
    fig.suptitle("Dynamic INT8 quantization on CPU: memory, speed and quality by model size", x=0.01, ha="left", fontweight="bold", y=0.98)
    save(fig, "quantization_tradeoff.png")



if __name__ == "__main__":
    main()
