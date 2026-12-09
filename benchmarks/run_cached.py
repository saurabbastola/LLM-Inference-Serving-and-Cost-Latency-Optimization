import argparse
from typing import Any, Dict

from benchmarks.run_utils import (
	init_redis,
	load_model,
	read_prompts,
	run_generation,
	summarize,
	write_json,
)


def parse_args() -> argparse.Namespace:
	p = argparse.ArgumentParser(description="Cached LLM inference benchmark (Redis optional)")
	p.add_argument("--model", required=True, help="HuggingFace model id or local path")
	p.add_argument("--prompts", required=True, help="Path to JSONL prompts file")
	p.add_argument("--metrics", required=True, help="Path to write metrics JSON")
	p.add_argument("--outputs", default="out/cached_outputs.json", help="Path to write generation outputs JSON")
	p.add_argument("--max-new-tokens", type=int, default=128)
	p.add_argument("--temperature", type=float, default=0.7)
	p.add_argument("--batch-size", type=int, default=1)
	p.add_argument("--device-map", default="auto")
	p.add_argument("--dtype", choices=["fp16", "bf16", "auto"], default="auto")
	p.add_argument("--redis-url", default=None, help="Redis URL, e.g., redis://localhost:6379")
	return p.parse_args()


def main() -> None:
	args = parse_args()
	pipeline, tokenizer = load_model(
		model_name=args.model,
		device_map=args.device_map,
		dtype=None if args.dtype == "auto" else args.dtype,
		load_in_8bit=False,
		load_in_4bit=False,
	)
	prompts = read_prompts(args.prompts)
	client = init_redis(args.redis_url)
	results, outputs = run_generation(
		text_gen=pipeline,
		tokenizer=tokenizer,
		prompts=prompts,
		max_new_tokens=args.max_new_tokens,
		temperature=args.temperature,
		batch_size=args.batch_size,
		redis_client=client,
		local_cache={},
	)
	summary = summarize(
		model_name=args.model,
		runtime="cached",
		batch_size=args.batch_size,
		max_new_tokens=args.max_new_tokens,
		results=results,
	)
	metrics: Dict[str, Any] = {
		"summary": summary.__dict__,
		"results": [r.__dict__ for r in results],
	}
	write_json(args.metrics, metrics)
	write_json(args.outputs, outputs)


if __name__ == "__main__":
	main()
