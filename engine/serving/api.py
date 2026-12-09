"""
Production FastAPI application for LLM inference serving.
Includes observability, caching, and cost tracking.
"""

import os
import time
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

try:
    from engine.serving.vllm_wrapper import VLLMEngine, create_engine
except ImportError:
    VLLMEngine = None
    create_engine = None

try:
    from engine.observability.metrics import MetricsCollector
except ImportError:
    MetricsCollector = None

try:
    from engine.caching.cache_manager import CacheManager
except ImportError:
    CacheManager = None

try:
    from dashboard.cost_calculator import CostCalculator
except ImportError:
    CostCalculator = None

app = FastAPI(
    title="LLM Inference Optimization Platform",
    version="0.2.0",
    description="Production-ready LLM serving with optimization and observability"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global components (initialized on startup)
engine: Optional[VLLMEngine] = None
metrics: Optional[MetricsCollector] = None
cache: Optional[CacheManager] = None
cost_calculator: Optional[CostCalculator] = None
start_time: float = time.time()


# Request/Response models
class GenerateRequest(BaseModel):
    prompt: str = Field(..., description="Input prompt")
    max_new_tokens: int = Field(64, ge=1, le=2048, description="Maximum tokens to generate")
    temperature: float = Field(0.7, ge=0.0, le=2.0, description="Sampling temperature")
    top_p: float = Field(0.95, ge=0.0, le=1.0, description="Top-p sampling")
    stop: Optional[List[str]] = Field(None, description="Stop sequences")
    use_cache: bool = Field(True, description="Use request-level caching")


class GenerateResponse(BaseModel):
    output: str = Field(..., description="Generated text")
    prompt_tokens: int = Field(..., description="Number of input tokens")
    generated_tokens: int = Field(..., description="Number of generated tokens")
    latency_ms: float = Field(..., description="Total latency in milliseconds")
    cache_hit: bool = Field(False, description="Whether response was cached")
    model: str = Field(..., description="Model used for generation")


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    cache_enabled: bool
    metrics_enabled: bool


@app.on_event("startup")
async def startup_event():
    """Initialize components on startup."""
    global engine, metrics, cache, cost_calculator, start_time
    
    start_time = time.time()
    
    # Initialize metrics collector
    try:
        if MetricsCollector:
            metrics = MetricsCollector()
    except Exception as e:
        print(f"Warning: Metrics not available: {e}")
    
    # Initialize cache manager
    try:
        if CacheManager:
            cache = CacheManager()
    except Exception as e:
        print(f"Warning: Cache not available: {e}")
    
    # Initialize cost calculator
    try:
        if CostCalculator:
            # Default to RTX 3080, can be configured via env var
            instance_type = os.getenv("GPU_INSTANCE_TYPE", "rtx_3080")
            cost_calculator = CostCalculator(instance_type=instance_type)
    except Exception as e:
        print(f"Warning: Cost calculator not available: {e}")
    
    # Note: Engine should be loaded via /load endpoint or environment variable
    model_name = os.getenv("MODEL_NAME")
    if model_name and create_engine:
        try:
            engine = create_engine(model_name)
            engine.load()
            print(f"Model {model_name} loaded on startup")
        except Exception as e:
            print(f"Warning: Could not load model on startup: {e}")


@app.get("/health", response_model=HealthResponse)
async def health():
    """Health check endpoint."""
    return HealthResponse(
        status="ok",
        model_loaded=engine is not None,
        cache_enabled=cache is not None,
        metrics_enabled=metrics is not None,
    )


@app.post("/generate", response_model=GenerateResponse)
async def generate(request: GenerateRequest, req: Request):
    """
    Generate text from a prompt.
    
    Supports:
    - Request-level caching
    - Metrics collection
    - Dynamic batching (via vLLM)
    """
    start_time = time.perf_counter()
    cache_hit = False
    
    # Check cache if enabled
    if request.use_cache and cache:
        cached_result = cache.get(request.prompt)
        if cached_result:
            cache_hit = True
            latency_ms = (time.perf_counter() - start_time) * 1000
            
            # Record cache hit metric
            if metrics:
                metrics.record_request(
                    prompt_tokens=cached_result.get("prompt_tokens", 0),
                    generated_tokens=cached_result.get("generated_tokens", 0),
                    latency_ms=latency_ms,
                    cache_hit=True,
                )
            
            return GenerateResponse(
                output=cached_result["output"],
                prompt_tokens=cached_result.get("prompt_tokens", 0),
                generated_tokens=cached_result.get("generated_tokens", 0),
                latency_ms=latency_ms,
                cache_hit=True,
                model=engine.model_name if engine else "unknown",
            )
    
    # Generate if no cache hit
    if not engine:
        raise HTTPException(
            status_code=503,
            detail="Model not loaded. Use /load endpoint or set MODEL_NAME environment variable."
        )
    
    try:
        # Generate using vLLM (supports dynamic batching)
        results = engine.generate(
            prompts=[request.prompt],
            max_tokens=request.max_new_tokens,
            temperature=request.temperature,
            top_p=request.top_p,
            stop=request.stop,
        )
        
        result = results[0]
        latency_ms = (time.perf_counter() - start_time) * 1000
        
        # Cache result if enabled
        if request.use_cache and cache:
            cache.set(
                request.prompt,
                {
                    "output": result["text"],
                    "prompt_tokens": result["prompt_tokens"],
                    "generated_tokens": result["generated_tokens"],
                }
            )
        
        # Record metrics
        if metrics:
            metrics.record_request(
                prompt_tokens=result["prompt_tokens"],
                generated_tokens=result["generated_tokens"],
                latency_ms=latency_ms,
                cache_hit=False,
            )
        
        return GenerateResponse(
            output=result["text"],
            prompt_tokens=result["prompt_tokens"],
            generated_tokens=result["generated_tokens"],
            latency_ms=latency_ms,
            cache_hit=False,
            model=engine.model_name,
        )
    
    except Exception as e:
        # Record error metric
        if metrics:
            metrics.record_error()
        
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")


@app.post("/load")
async def load_model(model_name: str, **kwargs):
    """
    Load a model into the serving engine.
    
    Args:
        model_name: HuggingFace model ID or path
        **kwargs: Additional vLLM parameters
    """
    global engine
    
    if not create_engine:
        raise HTTPException(
            status_code=501,
            detail="vLLM not available. Install with: pip install vllm"
        )
    
    try:
        engine = create_engine(model_name, **kwargs)
        engine.load()
        return {"status": "loaded", "model": model_name}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load model: {str(e)}")


@app.get("/metrics")
async def get_metrics():
    """Get current metrics (Prometheus format)."""
    if not metrics:
        raise HTTPException(status_code=503, detail="Metrics not available")
    
    return metrics.get_prometheus_metrics()


@app.get("/stats")
async def get_stats():
    """Get statistics summary."""
    if not metrics:
        return {"error": "Metrics not available"}
    
    return metrics.get_summary()


@app.get("/dashboard")
async def get_dashboard():
    """
    Get cost savings dashboard data.
    Returns real-time cost metrics, savings calculations, and performance data.
    """
    if not metrics:
        raise HTTPException(status_code=503, detail="Metrics not available")
    
    if not cost_calculator:
        raise HTTPException(status_code=503, detail="Cost calculator not available")
    
    # Get metrics summary
    metrics_summary = metrics.get_summary()
    
    # Calculate hours running
    hours_running = (time.time() - start_time) / 3600.0
    
    # Get dashboard data
    dashboard_data = cost_calculator.get_dashboard_data(
        metrics_summary=metrics_summary,
        hours_running=hours_running,
    )
    
    return {
        "status": "ok",
        "timestamp": time.time(),
        "uptime_hours": hours_running,
        "data": dashboard_data,
    }

