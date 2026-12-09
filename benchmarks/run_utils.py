import argparse
import hashlib
import os
import time
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import orjson
from transformers import AutoModelForCausalLM, AutoTokenizer, TextGenerationPipeline, pipeline

try:
	import torch
except Exception:  # pragma: no cover
	torch = None  # type: ignore

try:
	import redis
except Exception:  # pragma: no cover
	redis = None  # type: ignore


@dataclass
class PromptResult:
	prompt_id: str
	prompt_tokens: int
	generated_tokens: int
	ttfb_ms: float
	total_latency_ms: float
	throughput_tokens_per_s: float


@dataclass
class BenchmarkSummary:
	model_name: str
	runtime: str
	batch_size: int
	max_new_tokens: int
	total_prompts: int
	p50_latency_ms: float
	p95_latency_ms: float
	avg_ttfb_ms: float
	avg_throughput_tps: float
	gpu_memory_mb: Optional[float]


def _now_ms() -> float:
	return time.perf_counter() * 1000.0


def _count_tokens(tokenizer: AutoTokenizer, text: str) -> int:
	return len(tokenizer.encode(text))


def _gpu_memory_mb() -> Optional[float]:
	if torch is None:
		return None
	if torch.cuda.is_available():
		try:
			return float(torch.cuda.max_memory_allocated() / (1024 * 1024))
		except Exception:
			return float(torch.cuda.memory_allocated() / (1024 * 1024))
	return None


def _normalize_device_map(user_map: Optional[str]) -> str:
	# Default to CPU if CUDA is not available
	if user_map in (None, "auto"):
		if torch is not None and getattr(torch, "cuda", None) and torch.cuda.is_available():
			return "auto"
		return "cpu"
	return user_map  # "cpu" or other explicit value


def load_model(
	model_name: str,
	device_map: str = "auto",
	dtype: Optional[str] = None,
	load_in_8bit: bool = False,
	load_in_4bit: bool = False,
	offload_folder: Optional[str] = None,
) -> Tuple[TextGenerationPipeline, AutoTokenizer]:
	"""
	Load a text-generation pipeline for baseline/quantized runs.
	Defaults to CPU device_map when CUDA is unavailable. Supports optional offload folder.
	"""
	device_map = _normalize_device_map(device_map)
	tokenizer = AutoTokenizer.from_pretrained(model_name, use_fast=True)
	model_kwargs: Dict[str, Any] = {
		"device_map": device_map,
		"low_cpu_mem_usage": True,
	}
	if offload_folder:
		os.makedirs(offload_folder, exist_ok=True)
		model_kwargs["offload_folder"] = offload_folder
	if dtype == "fp16":
		model_kwargs["dtype"] = getattr(torch, "float16", None) if torch else None
	elif dtype == "bf16":
		model_kwargs["dtype"] = getattr(torch, "bfloat16", None) if torch else None

	# bitsandbytes needs CUDA; passing the flags bare is deprecated in transformers.
	if load_in_8bit or load_in_4bit:
		from transformers import BitsAndBytesConfig

		model_kwargs["quantization_config"] = BitsAndBytesConfig(
			load_in_8bit=load_in_8bit, load_in_4bit=load_in_4bit
		)

	# No silent CPU fallback: a failed quantized load must not be reported as a quantized run.
	model = AutoModelForCausalLM.from_pretrained(model_name, **model_kwargs)

	text_gen = pipeline(
		task="text-generation",
		model=model,
		tokenizer=tokenizer,
		return_full_text=False,
	)
	return text_gen, tokenizer


def load_cpu_model(model_name: str, quantize: str = "none"):
	"""FP32 model on CPU, optionally with INT8 dynamic quantization of every nn.Linear.

	This is the INT8 path for machines without CUDA (bitsandbytes needs CUDA).
	"""
	model = AutoModelForCausalLM.from_pretrained(model_name, dtype=torch.float32).eval()
	if quantize == "int8":
		# shortcut: torch.ao eager quantization is deprecated in favour of torchao; still works in torch 2.15.
		torch.backends.quantized.engine = "qnnpack" if "qnnpack" in torch.backends.quantized.supported_engines else "fbgemm"
		model = torch.ao.quantization.quantize_dynamic(model, {torch.nn.Linear}, dtype=torch.qint8)
	elif quantize != "none":
		raise ValueError(f"unknown quantize mode: {quantize}")
	return model, AutoTokenizer.from_pretrained(model_name)


def weight_bytes(model) -> int:
	"""Serialized state_dict size; counts packed INT8 weights correctly, unlike summing parameters."""
	import io

	buf = io.BytesIO()
	torch.save(model.state_dict(), buf)
	return buf.tell()


def init_redis(url: Optional[str]) -> Optional["redis.Redis"]:
	if url and redis is not None:
		try:
			client = redis.Redis.from_url(url)
			client.ping()
			return client
		except Exception:
			return None
	return None


def _hash_key(text: str) -> str:
	return hashlib.sha256(text.encode("utf-8")).hexdigest()


def run_generation(
	text_gen: TextGenerationPipeline,
	tokenizer: AutoTokenizer,
	prompts: List[Dict[str, str]],
	max_new_tokens: int,
	temperature: float,
	batch_size: int,
	redis_client: Optional["redis.Redis"] = None,
	local_cache: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Tuple[List[PromptResult], List[Dict[str, Any]]]:
	results: List[PromptResult] = []
	outputs: List[Dict[str, Any]] = []
	local_cache = local_cache or {}

	for i in range(0, len(prompts), batch_size):
		batch = prompts[i : i + batch_size]
		inputs = [p["prompt"] for p in batch]
		keys = [_hash_key(t) for t in inputs]

		cached_texts: List[Optional[str]] = [None] * len(inputs)
		if redis_client is not None:
			for idx, key in enumerate(keys):
				try:
					val = redis_client.get(key)
					cached_texts[idx] = val.decode("utf-8") if val else None
				except Exception:
					cached_texts[idx] = None

		# Fill from local cache where Redis miss
		for idx, key in enumerate(keys):
			if cached_texts[idx] is None and key in local_cache:
				cached_texts[idx] = local_cache[key]["text"]

		# Prepare generation inputs (misses only)
		to_generate_indices = [idx for idx, txt in enumerate(cached_texts) if txt is None]
		to_generate_texts = [inputs[idx] for idx in to_generate_indices]

		# Measure TTFB and total latencies per item in batch
		batch_start_ms = _now_ms()
		first_token_ms: Dict[int, float] = {}

		generated_texts: Dict[int, str] = {}
		if to_generate_texts:
			# Generate sequentially to measure TTFB accurately per prompt in simple way
			for rel_idx, text in enumerate(to_generate_texts):
				abs_idx = to_generate_indices[rel_idx]
				start_ms = _now_ms()
				# Note: streaming callback would be ideal for TTFB; we approximate with end-to-end for simplicity
				out = text_gen(
					text,
					max_new_tokens=max_new_tokens,
					temperature=temperature,
					do_sample=True,
					top_p=0.95,
				)
				first_token_ms[abs_idx] = _now_ms() - start_ms
				generated_texts[abs_idx] = out[0]["generated_text"] if out else ""

		batch_total_ms = _now_ms() - batch_start_ms

		# Consolidate outputs and metrics
		for rel_idx, p in enumerate(batch):
			text_in = inputs[rel_idx]
			key = keys[rel_idx]
			text_out = cached_texts[rel_idx] if cached_texts[rel_idx] is not None else generated_texts.get(rel_idx, "")

			if text_out and redis_client is not None:
				try:
					redis_client.setex(key, 86400, text_out)
				except Exception:
					pass
			if text_out:
				local_cache[key] = {"text": text_out}

			in_tokens = _count_tokens(tokenizer, text_in)
			out_tokens = _count_tokens(tokenizer, text_out)
			per_item_latency_ms = batch_total_ms / max(len(batch), 1)
			ttfb = first_token_ms.get(rel_idx, per_item_latency_ms)
			throughput = (out_tokens / (per_item_latency_ms / 1000.0)) if per_item_latency_ms > 0 else 0.0

			results.append(
				PromptResult(
					prompt_id=p.get("id", f"i{rel_idx}"),
					prompt_tokens=in_tokens,
					generated_tokens=out_tokens,
					ttfb_ms=ttfb,
					total_latency_ms=per_item_latency_ms,
					throughput_tokens_per_s=throughput,
				)
			)
			outputs.append({"id": p.get("id", f"i{rel_idx}"), "prompt": text_in, "output": text_out})

	return results, outputs


def summarize(
	model_name: str,
	runtime: str,
	batch_size: int,
	max_new_tokens: int,
	results: List[PromptResult],
) -> BenchmarkSummary:
	latencies = np.array([r.total_latency_ms for r in results], dtype=float)
	p50 = float(np.percentile(latencies, 50)) if len(latencies) else 0.0
	p95 = float(np.percentile(latencies, 95)) if len(latencies) else 0.0
	avg_ttfb = float(np.mean([r.ttfb_ms for r in results])) if results else 0.0
	avg_tps = float(np.mean([r.throughput_tokens_per_s for r in results])) if results else 0.0
	return BenchmarkSummary(
		model_name=model_name,
		runtime=runtime,
		batch_size=batch_size,
		max_new_tokens=max_new_tokens,
		total_prompts=len(results),
		p50_latency_ms=p50,
		p95_latency_ms=p95,
		avg_ttfb_ms=avg_ttfb,
		avg_throughput_tps=avg_tps,
		gpu_memory_mb=_gpu_memory_mb(),
	)


def read_prompts(path: str) -> List[Dict[str, str]]:
	items: List[Dict[str, str]] = []
	with open(path, "r", encoding="utf-8") as f:
		for line in f:
			line = line.strip()
			if not line:
				continue
			try:
				obj = orjson.loads(line)
				if isinstance(obj, dict) and "prompt" in obj:
					items.append(obj)
			except Exception:
				continue
	return items


def write_json(path: str, data: Any) -> None:
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "wb") as f:
		f.write(orjson.dumps(data, option=orjson.OPT_INDENT_2))
