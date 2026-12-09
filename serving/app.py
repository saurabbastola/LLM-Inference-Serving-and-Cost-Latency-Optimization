"""HF Transformers model server with optional INT8 quantization and semantic cache.

Runs on CPU, so it works anywhere (laptop, plain Docker). For GPU serving use
engine/serving/api.py (vLLM).

Env vars:
  MODEL_NAME                 HF model id (default facebook/opt-350m)
  QUANTIZE                   none | int8
  SEMANTIC_CACHE_THRESHOLD   cosine threshold, e.g. 0.9; unset disables the cache
  EMBED_MODEL                sentence-transformers model for the cache
"""

import os
import threading
import time
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

import torch
from fastapi import FastAPI
from pydantic import BaseModel, Field

from benchmarks.run_utils import load_cpu_model
from engine.caching.semantic_cache import DEFAULT_EMBED_MODEL, SemanticCache, load_embedder

state: Dict[str, Any] = {}
# One model instance, no batching: requests queue on this lock, which is what drives tail latency under load.
gen_lock = threading.Lock()


@asynccontextmanager
async def lifespan(_: FastAPI):
    state["model_name"] = os.getenv("MODEL_NAME", "facebook/opt-350m")
    state["quantize"] = os.getenv("QUANTIZE", "none")
    state["model"], state["tokenizer"] = load_cpu_model(state["model_name"], state["quantize"])
    threshold = os.getenv("SEMANTIC_CACHE_THRESHOLD")
    state["cache"] = (
        SemanticCache(load_embedder(os.getenv("EMBED_MODEL", DEFAULT_EMBED_MODEL)), float(threshold))
        if threshold
        else None
    )
    yield
    state.clear()


app = FastAPI(title="LLM serving benchmark server", version="0.3.0", lifespan=lifespan)


class GenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=4000)
    max_new_tokens: int = Field(64, ge=1, le=512)


class GenerateResponse(BaseModel):
    output: str
    generated_tokens: int
    latency_ms: float
    queue_ms: float
    cache_hit: bool
    similarity: Optional[float] = None


@app.get("/health")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "model": state.get("model_name"),
        "quantize": state.get("quantize"),
        "cache_entries": len(state["cache"]) if state.get("cache") is not None else None,
    }


@app.post("/generate", response_model=GenerateResponse)
def generate(req: GenerateRequest) -> GenerateResponse:  # sync: FastAPI runs it in a worker thread
    start = time.perf_counter()
    cache: Optional[SemanticCache] = state["cache"]
    sim, vec = None, None
    if cache is not None:
        hit, sim, vec = cache.lookup(req.prompt)
        if hit is not None:
            return GenerateResponse(
                output=hit["output"],
                generated_tokens=hit["generated_tokens"],
                latency_ms=(time.perf_counter() - start) * 1000,
                queue_ms=0.0,
                cache_hit=True,
                similarity=sim,
            )

    tok, model = state["tokenizer"], state["model"]
    ids = tok(req.prompt, return_tensors="pt")
    with gen_lock:
        queue_ms = (time.perf_counter() - start) * 1000
        with torch.inference_mode():
            out = model.generate(**ids, max_new_tokens=req.max_new_tokens, do_sample=False)
    new_tokens = out[0, ids["input_ids"].shape[1]:]
    text = tok.decode(new_tokens, skip_special_tokens=True)
    if cache is not None:
        cache.add(vec, {"output": text, "generated_tokens": len(new_tokens)})
    return GenerateResponse(
        output=text,
        generated_tokens=len(new_tokens),
        latency_ms=(time.perf_counter() - start) * 1000,
        queue_ms=queue_ms,
        cache_hit=False,
        similarity=sim,
    )
