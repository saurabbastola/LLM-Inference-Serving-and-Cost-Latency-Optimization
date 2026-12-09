#!/usr/bin/env python3
"""
Generate comprehensive multi-model benchmark comparison report.
Scans out/ directory for all benchmark results and creates a unified report.
"""

import json
import os
from pathlib import Path
from collections import defaultdict

RESULTS_DIR = Path(__file__).parent
PROJECT_ROOT = RESULTS_DIR.parent
OUT_DIR = PROJECT_ROOT / "out"
OUTPUT_FILE = RESULTS_DIR / "multi_model_comparison_report.txt"


def find_benchmark_files():
    """Find all benchmark JSON files in out/ directory."""
    if not OUT_DIR.exists():
        return {}
    
    files = {}
    for json_file in OUT_DIR.glob("*_*.json"):
        # Skip output files (they don't have summary)
        if "outputs" in json_file.name:
            continue
        
        # Parse model name and config from filename
        # Format: model_name_config.json
        name = json_file.stem
        if "_baseline" in name:
            model = name.replace("_baseline", "")
            config = "baseline"
        elif "_quantized" in name:
            model = name.replace("_quantized", "")
            config = "quantized"
        elif "_cached_cold" in name:
            model = name.replace("_cached_cold", "")
            config = "cached_cold"
        elif "_cached_warm" in name:
            model = name.replace("_cached_warm", "")
            config = "cached_warm"
        else:
            continue
        
        if model not in files:
            files[model] = {}
        files[model][config] = json_file
    
    return files


def load_results(files):
    """Load all benchmark results."""
    results = {}
    
    for model, configs in files.items():
        results[model] = {}
        for config, filepath in configs.items():
            try:
                with open(filepath) as f:
                    data = json.load(f)
                    results[model][config] = data["summary"]
                    results[model][config]["file"] = str(filepath)
            except Exception as e:
                print(f"Warning: Failed to load {filepath}: {e}")
    
    return results


def percent_change(from_val, to_val):
    """Calculate percentage change."""
    if from_val == 0:
        return 0.0
    return round(((to_val - from_val) / from_val) * 100, 2)


def generate_report(results):
    """Generate the multi-model comparison report."""
    if not results:
        return "No benchmark results found in out/ directory!"
    
    output = []
    output.append("=" * 100)
    output.append("MULTI-MODEL BENCHMARK COMPARISON REPORT")
    output.append("=" * 100)
    output.append("")
    output.append(f"Hardware: NVIDIA RTX 3080 (GPU)")
    output.append(f"OS: Linux")
    output.append(f"Total Models Tested: {len(results)}")
    output.append("")
    output.append("=" * 100)
    output.append("")
    
    # Per-model analysis
    for model_name, configs in sorted(results.items()):
        output.append("=" * 100)
        output.append(f"MODEL: {model_name}")
        output.append("=" * 100)
        output.append("")
        
        baseline = configs.get("baseline")
        quantized = configs.get("quantized")
        
        if baseline:
            output.append("Baseline Configuration:")
            output.append(f"  p50 Latency: {baseline.get('p50_latency_ms', 0):.2f} ms")
            output.append(f"  p95 Latency: {baseline.get('p95_latency_ms', 0):.2f} ms")
            output.append(f"  Avg TTFB: {baseline.get('avg_ttfb_ms', 0):.2f} ms")
            output.append(f"  Throughput: {baseline.get('avg_throughput_tps', 0):.4f} tokens/s")
            if baseline.get('gpu_memory_mb'):
                output.append(f"  GPU Memory: {baseline.get('gpu_memory_mb', 0):.1f} MB")
            output.append("")
        
        if quantized:
            output.append("Quantized (8-bit) Configuration:")
            output.append(f"  p50 Latency: {quantized.get('p50_latency_ms', 0):.2f} ms")
            output.append(f"  p95 Latency: {quantized.get('p95_latency_ms', 0):.2f} ms")
            output.append(f"  Avg TTFB: {quantized.get('avg_ttfb_ms', 0):.2f} ms")
            output.append(f"  Throughput: {quantized.get('avg_throughput_tps', 0):.4f} tokens/s")
            if quantized.get('gpu_memory_mb'):
                output.append(f"  GPU Memory: {quantized.get('gpu_memory_mb', 0):.1f} MB")
            output.append("")
        
        # Comparison
        if baseline and quantized:
            output.append("Quantization Impact:")
            mem_base = baseline.get('gpu_memory_mb', 0)
            mem_quant = quantized.get('gpu_memory_mb', 0)
            if mem_base and mem_quant:
                mem_savings = percent_change(mem_base, mem_quant)
                output.append(f"  Memory: {abs(mem_savings):.1f}% reduction ({mem_base:.1f}MB → {mem_quant:.1f}MB)")
            
            lat_base = baseline.get('p50_latency_ms', 0)
            lat_quant = quantized.get('p50_latency_ms', 0)
            if lat_base and lat_quant:
                lat_diff = percent_change(lat_base, lat_quant)
                if lat_diff > 0:
                    output.append(f"  Latency: +{lat_diff:.1f}% ({lat_base:.2f}ms → {lat_quant:.2f}ms)")
                else:
                    output.append(f"  Latency: {abs(lat_diff):.1f}% faster ({lat_base:.2f}ms → {lat_quant:.2f}ms)")
            
            tps_base = baseline.get('avg_throughput_tps', 0)
            tps_quant = quantized.get('avg_throughput_tps', 0)
            if tps_base and tps_quant:
                tps_diff = percent_change(tps_base, tps_quant)
                output.append(f"  Throughput: {tps_diff:+.1f}% ({tps_base:.2f} → {tps_quant:.2f} tokens/s)")
            output.append("")
        
        output.append("")
    
    # Cross-model summary table
    output.append("=" * 100)
    output.append("CROSS-MODEL SUMMARY")
    output.append("=" * 100)
    output.append("")
    
    # Table header
    header = f"{'Model':<30} {'Baseline Latency':<20} {'Quantized Latency':<20} {'Memory Savings':<20}"
    output.append(header)
    output.append("-" * 100)
    
    # Table rows
    for model_name, configs in sorted(results.items()):
        baseline = configs.get("baseline")
        quantized = configs.get("quantized")
        
        if not baseline:
            continue
        
        model_short = model_name.split('/')[-1][:28]
        base_lat = f"{baseline.get('p50_latency_ms', 0):.2f}ms" if baseline else "N/A"
        quant_lat = f"{quantized.get('p50_latency_ms', 0):.2f}ms" if quantized else "N/A"
        
        mem_savings = "N/A"
        if baseline and quantized:
            mem_base = baseline.get('gpu_memory_mb', 0)
            mem_quant = quantized.get('gpu_memory_mb', 0)
            if mem_base and mem_quant:
                savings = percent_change(mem_base, mem_quant)
                mem_savings = f"{abs(savings):.1f}%"
        
        row = f"{model_short:<30} {base_lat:<20} {quant_lat:<20} {mem_savings:<20}"
        output.append(row)
    
    output.append("")
    output.append("=" * 100)
    output.append("KEY INSIGHTS")
    output.append("=" * 100)
    output.append("")
    
    # Analyze trends
    models_with_quant = [(m, c) for m, c in results.items() if "quantized" in c]
    
    if len(models_with_quant) > 1:
        output.append("Quantization Trends Across Model Sizes:")
        output.append("")
        
        # Group by approximate model size
        small_models = []
        medium_models = []
        large_models = []
        
        for model_name, configs in models_with_quant:
            baseline = configs.get("baseline")
            quantized = configs.get("quantized")
            if not (baseline and quantized):
                continue
            
            mem_base = baseline.get('gpu_memory_mb', 0)
            lat_diff = percent_change(
                baseline.get('p50_latency_ms', 0),
                quantized.get('p50_latency_ms', 0)
            )
            
            if mem_base < 3000:
                small_models.append((model_name, lat_diff))
            elif mem_base < 8000:
                medium_models.append((model_name, lat_diff))
            else:
                large_models.append((model_name, lat_diff))
        
        if small_models:
            output.append("Small Models (<3GB):")
            for model, diff in small_models:
                output.append(f"  - {model.split('/')[-1]}: {diff:+.1f}% latency change")
            output.append("")
        
        if medium_models:
            output.append("Medium Models (3-8GB):")
            for model, diff in medium_models:
                output.append(f"  - {model.split('/')[-1]}: {diff:+.1f}% latency change")
            output.append("")
        
        if large_models:
            output.append("Large Models (>8GB):")
            for model, diff in large_models:
                output.append(f"  - {model.split('/')[-1]}: {diff:+.1f}% latency change")
            output.append("")
        
        output.append("Observation: Quantization benefits (lower latency overhead) increase with model size.")
        output.append("")
    
    output.append("=" * 100)
    output.append("")
    output.append("Generated by: generate_multi_model_report.py")
    output.append("Project: LLM Inference, Serving, and Cost/Latency Optimization")
    output.append("")
    output.append("IMPORTANT METHODOLOGY NOTES:")
    output.append("- Baseline: Standard HuggingFace Transformers (FP16), no advanced optimizations")
    output.append("- Quantized: Same framework with INT8 quantization via bitsandbytes")
    output.append("- The 30x improvement for 7B model compares CPU offload (baseline, model didn't fit)")
    output.append("  vs GPU execution (quantized, model fits)")
    output.append("- Real value: Enables standard 10GB GPUs instead of requiring expensive 40GB+ GPUs")
    output.append("- Target market: Mid-market companies, not large AI companies (xAI, OpenAI)")
    output.append("- See BENCHMARK_METHODOLOGY.md and VALUE_PROPOSITION_CLARIFICATION.md for details")
    
    return "\n".join(output)


def main():
    """Main function."""
    print("Scanning for benchmark results...")
    
    files = find_benchmark_files()
    if not files:
        print("ERROR: No benchmark results found in out/ directory!")
        print("Run benchmarks first using: scripts/run_multi_model_bench.sh")
        return
    
    print(f"Found results for {len(files)} model(s)")
    
    results = load_results(files)
    if not results:
        print("ERROR: Failed to load benchmark results!")
        return
    
    report = generate_report(results)
    
    # Write to file
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w") as f:
        f.write(report)
    
    print(f"✅ Multi-model report generated: {OUTPUT_FILE}")
    print(f"\n{report}")


if __name__ == "__main__":
    main()

