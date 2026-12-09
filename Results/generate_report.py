#!/usr/bin/env python3
"""
Generate comprehensive benchmark comparison report.
Run this script from the project root to regenerate the comparison report.
"""

import json
import os
from pathlib import Path

# Paths relative to project root
RESULTS_DIR = Path(__file__).parent
RAW_RESULTS_DIR = RESULTS_DIR / "raw_results"
OUTPUT_FILE = RESULTS_DIR / "comparison_report.txt"

# Map of benchmark names to file paths (relative to project root)
FILES = {
    "Baseline (GPU)": "out/baseline.json",
    "Quantized (8-bit)": "out/quantized.json",
    "Cached (Cold)": "out/cached_cold.json",
    "Cached (Warm)": "out/cached_warm.json",
}


def load_results():
    """Load all benchmark results."""
    results = {}
    project_root = Path(__file__).parent.parent
    
    for name, rel_path in FILES.items():
        full_path = project_root / rel_path
        if full_path.exists():
            with open(full_path) as f:
                data = json.load(f)
                results[name] = data["summary"]
        else:
            print(f"Warning: {full_path} not found")
    
    return results


def percent_change(from_val, to_val):
    """Calculate percentage change."""
    if from_val == 0:
        return 0.0
    return round(((to_val - from_val) / from_val) * 100, 2)


def generate_report(results):
    """Generate the comparison report."""
    if not results:
        return "No results found!"
    
    output = []
    output.append("=" * 80)
    output.append("COMPREHENSIVE BENCHMARK COMPARISON")
    output.append("=" * 80)
    output.append("")
    output.append(f"Model: {list(results.values())[0]['model_name']}")
    output.append(f"Hardware: NVIDIA RTX 3080 (GPU)")
    output.append(f"OS: Linux (Razer X Lambda laptop)")
    output.append(f"Prompts: {list(results.values())[0]['total_prompts']}")
    output.append(f"Max New Tokens: {list(results.values())[0]['max_new_tokens']}")
    output.append(f"Batch Size: {list(results.values())[0]['batch_size']}")
    output.append("")
    output.append("=" * 80)
    output.append("")
    
    # Metrics table
    metrics = [
        ("p50 Latency (ms)", "p50_latency_ms"),
        ("p95 Latency (ms)", "p95_latency_ms"),
        ("Avg TTFB (ms)", "avg_ttfb_ms"),
        ("Throughput (tokens/s)", "avg_throughput_tps"),
    ]
    
    if any("gpu_memory_mb" in r and r.get("gpu_memory_mb") for r in results.values()):
        metrics.append(("GPU Memory (MB)", "gpu_memory_mb"))
    
    # Header
    header = f"{'Metric':<25}"
    for name in results.keys():
        header += f"{name[:20]:<20}"
    output.append(header)
    output.append("-" * 80)
    
    # Data rows
    for metric_name, metric_key in metrics:
        row = f"{metric_name:<25}"
        for name in results.keys():
            val = results[name].get(metric_key, 0)
            if val:
                if "memory" in metric_name.lower():
                    row += f"{val:<20.1f}"
                elif "tokens" in metric_name.lower():
                    row += f"{val:<20.4f}"
                else:
                    row += f"{val:<20.2f}"
            else:
                row += f"{'N/A':<20}"
        output.append(row)
    
    output.append("")
    output.append("=" * 80)
    output.append("KEY INSIGHTS:")
    output.append("=" * 80)
    output.append("")
    
    # Detailed insights
    baseline = results.get("Baseline (GPU)")
    quantized = results.get("Quantized (8-bit)")
    
    if baseline and quantized:
        mem_base = baseline.get("gpu_memory_mb", 0)
        mem_quant = quantized.get("gpu_memory_mb", 0)
        if mem_base and mem_quant:
            mem_savings = percent_change(mem_base, mem_quant)
            output.append(f"✅ Quantization Memory Savings: {abs(mem_savings):.1f}% ({mem_base:.1f}MB → {mem_quant:.1f}MB)")
            output.append(f"   → Enables running multiple models or larger models on same GPU")
        
        lat_base = baseline.get("p50_latency_ms", 0)
        lat_quant = quantized.get("p50_latency_ms", 0)
        if lat_base and lat_quant:
            lat_diff = percent_change(lat_base, lat_quant)
            if lat_diff > 0:
                output.append(f"⚠️  Quantization Latency: +{lat_diff:.1f}% slower ({lat_base:.2f}ms → {lat_quant:.2f}ms)")
                output.append(f"   → Overhead for small models; benefits increase with larger models")
            else:
                output.append(f"✅ Quantization Latency: {abs(lat_diff):.1f}% faster")
        
        tps_base = baseline.get("avg_throughput_tps", 0)
        tps_quant = quantized.get("avg_throughput_tps", 0)
        if tps_base and tps_quant:
            tps_diff = percent_change(tps_base, tps_quant)
            output.append(f"📊 Throughput Impact: {tps_diff:+.1f}% ({tps_base:.2f} → {tps_quant:.2f} tokens/s)")
    
    output.append("")
    if baseline:
        output.append(f"✅ Best Performance: Baseline (GPU) - {baseline.get('avg_throughput_tps', 0):.2f} tokens/sec")
    if quantized:
        output.append(f"✅ Best Memory Efficiency: Quantized (8-bit) - {quantized.get('gpu_memory_mb', 0):.1f}MB")
    
    output.append("")
    output.append("=" * 80)
    output.append("RECOMMENDATIONS:")
    output.append("=" * 80)
    output.append("")
    output.append("1. For opt-1.3b on RTX 3080: Use baseline (FP32) - fastest performance")
    output.append("2. For larger models (7B+): Quantization will show more benefits")
    output.append("3. For production: Use caching for repeated queries")
    output.append("4. For cost optimization: Quantization helps when running multiple models")
    output.append("5. For memory-constrained environments: Quantization is essential")
    output.append("")
    output.append("=" * 80)
    output.append("")
    output.append("Generated by: generate_report.py")
    output.append("Project: LLM Inference, Serving, and Cost/Latency Optimization")
    output.append("")
    output.append("METHODOLOGY: Baseline uses standard HuggingFace Transformers at the default dtype (FP32).")
    output.append("See the Methodology section of README.md.")
    
    return "\n".join(output)


def main():
    """Main function."""
    print("Generating benchmark comparison report...")
    
    results = load_results()
    if not results:
        print("ERROR: No benchmark results found!")
        print("Make sure you've run the benchmarks and results are in the 'out/' directory.")
        return
    
    report = generate_report(results)
    
    # Write to file
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w") as f:
        f.write(report)
    
    print(f"✅ Report generated: {OUTPUT_FILE}")
    print(f"\n{report}")


if __name__ == "__main__":
    main()

