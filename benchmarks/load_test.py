"""Closed-loop load test against serving/app.py: N concurrent clients replay a workload, per-request results saved.

python -m benchmarks.load_test --regime baseline --concurrency 4 --out Results/raw/load_baseline_c4.json
"""

import argparse
import asyncio
import json
import time
from pathlib import Path

import httpx


async def run(args) -> dict:
    items = [json.loads(line) for line in open(args.workload) if line.strip()]
    queue: asyncio.Queue = asyncio.Queue()
    for it in items:
        queue.put_nowait(it)
    records = []

    async with httpx.AsyncClient(base_url=args.url, timeout=600) as client:
        info = (await client.get("/health")).json()
        # Warm-up with prompts outside the workload so first-call overhead isn't measured.
        for _ in range(2):
            await client.post("/generate", json={"prompt": "Hello, how are you?", "max_new_tokens": args.max_new_tokens})

        async def worker():
            while not queue.empty():
                it = queue.get_nowait()
                t0 = time.perf_counter()
                r = await client.post("/generate", json={"prompt": it["prompt"], "max_new_tokens": args.max_new_tokens})
                r.raise_for_status()
                body = r.json()
                records.append({
                    "id": it["id"],
                    "kind": it.get("kind"),
                    "client_latency_ms": (time.perf_counter() - t0) * 1000,
                    "server_latency_ms": body["latency_ms"],
                    "queue_ms": body["queue_ms"],
                    "generated_tokens": body["generated_tokens"],
                    "cache_hit": body["cache_hit"],
                    "similarity": body["similarity"],
                })

        wall = time.perf_counter()
        await asyncio.gather(*(worker() for _ in range(args.concurrency)))
        wall = time.perf_counter() - wall

    return {
        "regime": args.regime,
        "concurrency": args.concurrency,
        "server": info,
        "max_new_tokens": args.max_new_tokens,
        "wall_s": wall,
        "requests": records,
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--regime", required=True, help="label stored with the results, e.g. baseline / int8 / semantic_cache")
    p.add_argument("--concurrency", type=int, default=1)
    p.add_argument("--workload", default="data/workload.jsonl")
    p.add_argument("--url", default="http://127.0.0.1:8000")
    p.add_argument("--max-new-tokens", type=int, default=32)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    result = asyncio.run(run(args))
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(result, indent=1))
    lat = sorted(r["client_latency_ms"] for r in result["requests"])
    print(f"{args.regime} c={args.concurrency}: n={len(lat)} p50={lat[len(lat) // 2]:.0f}ms max={lat[-1]:.0f}ms wall={result['wall_s']:.0f}s")


if __name__ == "__main__":
    main()
